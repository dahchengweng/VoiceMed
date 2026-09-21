import os
import json
import requests
import chromadb
from app.services.config_service import ConfigService
from app.services.log_service import LogService

class VectorService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(VectorService, cls).__new__(cls)
            
            # 1. 初始化全域設定與日誌單例
            config = ConfigService()
            cls._instance.log = LogService()
            
            # 2. 載入存儲路徑與本地 Ollama 連線參數
            cls._instance.db_path = config.get("storage.vector_db_path", "chroma_db")
            cls._instance.rag_dataset_dir = config.get("storage.rag_dataset", "rag_dataset")
            
            # 將 Ollama 的 generate 網址重構為 embeddings API 專用網址
            generate_url = config.get("ollama.api_url", "http://localhost:11434/api/generate")
            cls._instance.ollama_emb_url = generate_url.replace("generate", "embeddings")
            
            # 關鍵修正：獨立讀取專用的向量模型設定 (例如 bge-m3:latest)
            cls._instance.model_name = config.get("ollama.embedding_model_name", "bge-m3:latest")
            cls._instance.timeout = config.get("ollama.timeout", 60)
            
            # 3. 初始化本地持久化 ChromaDB 客戶端與醫療專屬 Collection
            cls._instance.client = chromadb.PersistentClient(path=cls._instance.db_path)
            cls._instance.collection = cls._instance.client.get_or_create_collection(
                name="taiwan_medical_rag_collection"
            )
            
            cls._instance.log.info(f"[VectorService] 單例初始化成功。指定向量 Embedding 模型: {cls._instance.model_name}")
            
        return cls._instance

    def _get_embedding(self, text: str) -> list:
        """ 呼叫本地 Ollama 專用模型取得文字的特徵向量 """
        payload = {
            "model": self.model_name,
            "prompt": text
        }
        try:
            response = requests.post(self.ollama_emb_url, json=payload, timeout=self.timeout)
            if response.status_code == 200:
                return response.json().get("embedding", [])
            
            self.log.error(f"[VectorService] ❌ Ollama 嵌入伺服器回傳錯誤狀態碼: {response.status_code}")
            return []
        except Exception as e:
            self.log.error(f"[VectorService] ❌ 呼叫 Ollama Embedding 發生異常: {str(e)}")
            return []

    def import_datasets_from_config(self):
        """ 讀取配置目錄下的大科別 JSON 檔案，大批量導入向量資料庫 """
        dataset_dir = self.rag_dataset_dir
        
        if not os.path.exists(dataset_dir):
            self.log.error(f"[VectorService] ❌ 找不到配置的原始語料資料夾: {dataset_dir}，請先執行 main.py")
            return
            
        self.log.info(f"[VectorService] 📦 開始將 [{dataset_dir}/] 目錄下的合併問答對大批量導入 ChromaDB...")
        file_count = 0
        pair_count = 0
        
        for filename in os.listdir(dataset_dir):
            if filename.endswith(".json"):
                file_count += 1
                file_path = os.path.join(dataset_dir, filename)
                
                with open(file_path, "r", encoding="utf-8") as f:
                    try:
                        data = json.load(f)
                    except Exception as e:
                        self.log.warning(f"[VectorService] ⚠️ 檔案 {filename} 格式損毀，跳過。錯誤: {str(e)}")
                        continue
                        
                category = data.get("category", "未分類")
                self.log.info(f"[VectorService] 🔄 正在執行向量化並導入大檔案: {filename} (醫療科別: {category})...")
                
                for idx, qa in enumerate(data.get("qa_pairs", [])):
                    q_text = qa.get("question", "").strip()
                    a_text = qa.get("answer", "").strip()
                    
                    if not q_text or not a_text:
                        continue
                        
                    # 融合檢索文檔，並以前台病患可能發問的「問題」計算特徵向量
                    combined_document = f"醫療科別: {category}\n常見問題: {q_text}\n語音建議: {a_text}"
                    vector = self._get_embedding(q_text)
                    
                    if not vector:
                        self.log.warning(f"[VectorService]   ⚠️ 無法取得問題 '{q_text[:12]}...' 的特徵向量，跳過此題。")
                        continue
                        
                    # 建立唯一的 Document ID，防止重複導入時撞名
                    doc_id = f"{category}_{filename.replace('.json', '')}_{idx}"
                    
                    # 寫入 ChromaDB 向量集合
                    self.collection.upsert(
                        ids=[doc_id],
                        embeddings=[vector],
                        documents=[combined_document],
                        metadatas=[{
                            "category": category,
                            "question": q_text,
                            "answer": a_text,
                            "source_url": data.get("source_url", "本土醫學指南")
                        }]
                    )
                    pair_count += 1
                    
        self.log.info(f"[VectorService] 🎉 批量導入大功告成！共成功讀取 {file_count} 個科別檔案，寫入 {pair_count} 組台灣語音問答對。")
        self.log.info(f"[VectorService] 💾 向量庫已安全持久化保存於根目錄下的: [{self.db_path}/]\n")

    def query_closest_medical_qa(self, patient_question: str, n_results: int = 1) -> list:
        """ 當前台病患用文字或語音發問時，透過特徵向量比對出最接近的醫學知識 """
        query_vector = self._get_embedding(patient_question)
        if not query_vector:
            return []
            
        results = self.collection.query(
            query_embeddings=[query_vector],
            n_results=n_results
        )
        
        # 結構化萃取 ChromaDB 的回傳結果中的元數據 (Metadatas)
        metadatas = results.get("metadatas", [[]])
        if metadatas and len(metadatas) > 0 and len(metadatas[0]) > 0:
            return metadatas[0]  # 回傳包含匹配對象元數據的 list
        return []
