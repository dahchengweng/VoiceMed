# tools/tool_vector_builder.py
import os
import json
import sqlite3
import requests
import chromadb
import sys

# 🎯 系統路徑天險防線：確保工具在子資料夾內執行時，也能順利 import 根目錄的 app 模組
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if base_dir not in sys.path:
    sys.path.append(base_dir)

from app.services.config_service import ConfigService

class VectorBuilderTool:
    def __init__(self, base_dir, chroma_name="chroma_db", sqlite_name="voicemed.sqlite3", embedding_model="bge-m3:latest"):
        """ 初始化雙料資料庫建庫工具，並對齊專案根目錄 """
        self.base_dir = base_dir
        
        # 🎯 核心路徑修正：確保資料庫檔案都存放在專案的根目錄下，而非 tools 資料夾內
        self.chroma_path = os.path.join(self.base_dir, chroma_name)
        self.sqlite_path = os.path.join(self.base_dir,"chroma_db", sqlite_name)
        
        self.model_name = embedding_model
        self.ollama_emb_url = "http://localhost:11434/api/embeddings"
        
        # 1. 初始化 SQLite 實體資料庫與資料表
        self._init_sqlite()
        
        # 2. 初始化持久化儲存的 ChromaDB 客戶端
        self.chroma_client = chromadb.PersistentClient(path=self.chroma_path)
        self.collection = self.chroma_client.get_or_create_collection(
            name="medical_qa", 
            metadata={"hnsw:space": "cosine"}
        )
        print(f"🗄️  SQLite 封存庫就緒：{self.sqlite_path}")
        print(f"📊 ChromaDB 向量庫就緒：{self.chroma_path} (集合名稱: medical_qa)")

    def _init_sqlite(self):
        """ 初始化 SQLite 的資料表結構 """
        with sqlite3.connect(self.sqlite_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS qa_dataset (
                    id TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    source_url TEXT,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def _get_embedding(self, text: str) -> list:
        """ 呼叫本地 Ollama 的 bge-m3:latest 模型將文字轉為特徵向量 """
        payload = {
            "model": self.model_name,
            "prompt": text
        }
        try:
            response = requests.post(self.ollama_emb_url, json=payload, timeout=30)
            if response.status_code == 200:
                return response.json().get("embedding", [])
        except Exception as e:
            print(f"   ❌ 擷取特徵向量失敗，請確認 Ollama 後台運作中。原因: {e}")
        return []

    def build_from_json(self, json_path: str):
        """ 讀取單一 JSON 檔案並將問答資料批次刷入雙資料庫 """
        if not os.path.exists(json_path):
            print(f"❌ 找不到目標檔案: {json_path}")
            return

        with open(json_path, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except Exception as e:
                print(f"❌ 讀取 JSON 格式損毀 ({os.path.basename(json_path)}): {e}")
                return

        category = data.get("category", "未分類")
        qa_pairs = data.get("qa_pairs", [])
        
        if not qa_pairs:
            print(f"ℹ️  檔案內無任何問答對，跳過: {os.path.basename(json_path)}")
            return

        print(f"\n🚀 正在將分類 【{category}】 共 {len(qa_pairs)} 筆問答刷入資料庫...")
        
        success_count = 0
        
        with sqlite3.connect(self.sqlite_path) as conn:
            cursor = conn.cursor()
            
            for idx, qa in enumerate(qa_pairs, 1):
                question = qa.get("question", "").strip()
                answer = qa.get("answer", "").strip()
                source_url = qa.get("source_url", "").strip()
                
                if not question or not answer:
                    continue
                
                # 生成這筆問答的唯一標記 ID
                doc_id = f"qa_{category}_{idx}_{hash(question) & 0xffffffff}"
                
                # A. 檢查 SQLite 是否已經有相同的 ID (重複防禦)
                cursor.execute("SELECT 1 FROM qa_dataset WHERE id = ?", (doc_id,))
                if cursor.fetchone():
                    continue

                # B. 呼叫本地模型計算 Question 的語意向量
                vector = self._get_embedding(question)
                if not vector:
                    print(f"   ⚠️ 跳過第 {idx} 題，因無法計算特徵向量。")
                    continue
                
                # C. 寫入 ChromaDB 向量庫 (用於前台語意檢索)
                self.collection.add(
                    embeddings=[vector],
                    documents=[question],
                    metadatas=[{
                        "category": category,
                        "source_url": source_url,
                        "answer": answer
                    }],
                    ids=[doc_id]
                )
                
                # D. 寫入 SQLite 實體庫 (用於結構化後台備份)
                cursor.execute("""
                    INSERT OR IGNORE INTO qa_dataset (id, category, source_url, question, answer)
                    VALUES (?, ?, ?, ?, ?)
                """, (doc_id, category, source_url, question, answer))
                
                success_count += 1
                if success_count % 10 == 0:
                    print(f"   已成功灌入 {success_count} 筆資料...")
            
            conn.commit()
            
        print(f"   ✅ 分類【{category}】建庫完畢！成功新增 {success_count} 筆知識至雙資料庫中。")

def main():
    print("==================================================")
    print("💎 啟動：多來源中繼 JSON 一鍵雙料資料庫建庫工具 (Tools專用版)")
    print("==================================================")

    # 🔍 自動定位根目錄
    current_tool_dir = os.path.dirname(os.path.abspath(__file__))
    project_root_dir = os.path.dirname(current_tool_dir)
    
    # 初始化建庫工具
    builder = VectorBuilderTool(base_dir=project_root_dir)
    
    # 定位根目錄下的 rag_dataset 資料夾
    rag_dir = os.path.join(project_root_dir, "rag_dataset")
    
    if not os.path.exists(rag_dir):
        print(f"❌ 錯誤：找不到存放中繼資料的【{rag_dir}】資料夾，請先確認爬蟲或多媒體工具是否已運行並生成 JSON！")
        return
        
    # 撈出資料夾下所有的 .json 檔案
    json_files = [os.path.join(rag_dir, f) for f in os.listdir(rag_dir) if f.endswith(".json")]
    
    if not json_files:
        print(f"⚠️ 提示：在【{rag_dir}】內沒有發現任何中繼 .json 檔案。")
        return
        
    print(f"📂 偵測到共有 {len(json_files)} 個科別知識包待處理...")
    
    # 全自動輪巡灌庫
    for json_path in json_files:
        builder.build_from_json(json_path)
        
    print("\n==================================================")
    print("🏁 🎉 全自動建庫任務全面竣工！")
    print(f"💡 你的 ChromaDB 向量庫與 voicemed.sqlite3 (皆在根目錄) 已封裝為最新狀態！")
    print("==================================================")

if __name__ == "__main__":
    main()
