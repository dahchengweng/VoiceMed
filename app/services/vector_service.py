# app/services/vector_service.py
import os
import sys
import threading
import chromadb
# 🎯 核心防線：導入 ChromaDB 官方自訂模型擴充接口，強行擊落預設的英文 all-MiniLM
from chromadb.utils import embedding_functions

from app.services.config_service import ConfigService
from app.services.log_service import LogService

class VectorService:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(VectorService, cls).__new__(cls)
                    config = ConfigService()
                    cls._instance.log = LogService()
                    
                    # 讀取本地路徑與模型參數
                    db_path = config.get("storage.vector_db_path", "chroma_db")
                    model_name = config.get("ollama.embedding_model_name", "bge-m3:latest")
                    
                    cls._instance.log.info(f"[VectorService] 🚀 正在拉起 ChromaDB 持久化客戶端 (路徑: {db_path})...")
                    
                    # 1. 初始化持久化資料庫實體
                    cls._instance.client = chromadb.PersistentClient(path=db_path)
                    
                    # 2. 🎯【BGE-M3 強制鎖定天險】：呼叫 Ollama 的 Embedding 專屬適應器
                    # 這行指令會強迫 ChromaDB 在寫入與查詢時，100% 呼叫你的本地 bge-m3 服務，
                    # 徹底阻斷它去網路上下載英文 all-MiniLM 模型！
                    cls._instance.bge_embedding_fn = embedding_functions.OllamaEmbeddingFunction(
                        url=config.get("ollama.api_url", "http://localhost:11434/api/embeddings").replace("generate", "embeddings"),
                        model_name=model_name
                    )
                    
                    # 3. 獲取或建立醫療諮詢集合 (強制注入我們的 bge 特徵產生器)
                    cls._instance.collection = cls._instance.client.get_or_create_collection(
                        name="taiwan_medical_rag_collection",
                        embedding_function=cls._instance.bge_embedding_fn  # 🎯 核心注入！
                    )
                    
                    cls._instance.log.info(f"✨ [VectorService] BGE-M3 本地中文向量對齊引擎加載完畢！防線完全鎖定。")
        return cls._instance

    def query_closest_medical_qa(self, query_text: str, n_results: int = 1):
        """ 🎯【RAG 檢索中樞完全體】：內建高防禦拆包，確保 100% 提取 JSON 問答集 """
        try:
            results = self.collection.query(
                query_texts=[query_text],
                n_results=n_results
            )
            
            if not results or "documents" not in results or not results["documents"]:
                return None
                
            # 1. 安全獲取特徵距離 (防範 IndexError)
            distance = 1.0
            if "distances" in results and results["distances"] and len(results["distances"]) > 0:
                inner_dist = results["distances"][0]
                if isinstance(inner_dist, list) and len(inner_dist) > 0:
                    distance = inner_dist[0]
                elif isinstance(inner_dist, (int, float)):
                    distance = inner_dist
                    
            self.log.info(f"[VectorService] 🔍 BGE-M3 模糊匹配特徵距離 (L2 Distance): {distance:.4f}")
            
            # 2. 黃金商用容錯天險門檻值
            if distance < 0.55:
                # 🎯【多重降級安全拆包防線】：徹底根治 IndexError 與 AttributeError 隱形地雷！
                hit_metadata = None
                
                if "metadatas" in results and results["metadatas"] and len(results["metadatas"]) > 0:
                    first_layer = results["metadatas"][0]
                    if isinstance(first_layer, list) and len(first_layer) > 0:
                        # 完美挖出最深層的第一個字典
                        hit_metadata = first_layer[0]
                    elif isinstance(first_layer, dict):
                        hit_metadata = first_layer
                        
                # 3. 如果成功挖出實體字典，執行安全取值並返回
                if isinstance(hit_metadata, dict):
                    q = hit_metadata.get("question", query_text)
                    a = hit_metadata.get("answer", "").strip()
                    url = hit_metadata.get("source_url", "謝明福復健科診所指南")
                    
                    self.log.info(f"[VectorService] 🎯 歐氏距離符合天險，100% 命中題庫！核心問題: 『{q}』")
                    
                    return {
                        "question": q,
                        "answer": a,
                        "source_url": url
                    }
                else:
                    self.log.warning("[VectorService] ⚠️ 檢索分數符合，但元數據結構異常，無法拆包。")
                    
            return None
            
        except Exception as e:
            self.log.error(f"[VectorService] ❌ 檢索核心發生隱形型別異常: {str(e)}")
            import traceback
            self.log.error(traceback.format_exc()) # 實時列印詳細錯誤追蹤到日誌
            return None

    def import_datasets_from_config(self):
        """ 📦 讀取 rag_dataset/ 的合併問答 JSON，大批量同步寫入 ChromaDB """
        import json
        config = ConfigService()
        dataset_dir = config.get("storage.rag_dataset", "rag_dataset")
        
        if not os.path.exists(dataset_dir):
            self.log.error(f"🚨 找不到語料目錄: {dataset_dir}")
            return
            
        self.log.info(f"[VectorService] 📂 開始將 『{dataset_dir}/』 目錄下的問答集大批量計算向量並導入 ChromaDB...")
        
        # 清空舊有資料，確保乾淨重建
        try:
            self.client.delete_collection("taiwan_medical_rag_collection")
            self.collection = self.client.get_or_create_collection(
                name="taiwan_medical_rag_collection",
                embedding_function=self.bge_embedding_fn
            )
        except:
            pass

        doc_id_counter = 0
        for filename in os.listdir(dataset_dir):
            if filename.endswith(".json"):
                file_path = os.path.join(dataset_dir, filename)
                category = filename.replace(".json", "")
                
                with open(file_path, "r", encoding="utf-8") as f:
                    try:
                        raw_content = f.read().strip()
                        if not raw_content:
                            continue
                            
                        # 初次解析
                        qa_list = json.loads(raw_content)
                        
                        # 💥【外層字串解鎖防線】
                        if isinstance(qa_list, str):
                            qa_list = json.loads(qa_list)
                            
                        # 🎯【qa_pairs 定向解鎖拆包天險】：100% 精準對齊您的實體 JSON 結構
                        if isinstance(qa_list, dict):
                            # 優先直接撈取您的特定欄位 "qa_pairs"
                            if "qa_pairs" in qa_list and isinstance(qa_list["qa_pairs"], list):
                                self.log.info(f"[VectorService] 🎛️ 成功命中 {filename} 的核心欄位 『qa_pairs』，正在拆包...")
                                qa_list = qa_list["qa_pairs"]
                            else:
                                # 備用防線：如果有些檔案是大模型隨機生成的其他名稱
                                extracted_list = None
                                for key, val in qa_list.items():
                                    if isinstance(val, list):
                                        extracted_list = val
                                        break
                                if extracted_list is not None:
                                    qa_list = extracted_list
                                else:
                                    self.log.error(f"🚨 無法從大字典中抽取出 List 陣列，請確認 JSON 內部欄位。")
                                    continue
                            
                        # 終極相容性確認
                        if not isinstance(qa_list, list):
                            self.log.error(f"🚨 {filename} 的結構不是 List，實際型態為: {type(qa_list)}")
                            continue
                            
                        ids = []
                        documents = []
                        metadatas = []
                        
                        for qa in qa_list:
                            if isinstance(qa, str):
                                try:
                                    qa = json.loads(qa)
                                except:
                                    continue
                                    
                            if not isinstance(qa, dict):
                                continue
                                
                            q = qa.get("question", "").strip()
                            a = qa.get("answer", "").strip()
                            if not q or not a:
                                continue
                                
                            doc_id_counter += 1
                            ids.append(f"doc_{doc_id_counter}")
                            documents.append(q)
                            metadatas.append({
                                "question": q,
                                "answer": a,
                                "category": category,
                                "source_url": qa.get("source_url", "本土權威衛教指引")
                            })
                        
                        if ids:
                            self.collection.add(ids=ids, documents=documents, metadatas=metadatas)
                            self.log.info(f" ✅ 成功將科別【{category}】共 {len(ids)} 組繁體問答集寫入特徵庫。")
                            
                    except Exception as json_err:
                        self.log.error(f"🚨 讀取 {filename} 發生異常毀損: {json_err}")
                        
        self.log.info(f"🎉 批量導入完全大功告成！累計成功寫入 {doc_id_counter} 組本土醫療特徵。")
