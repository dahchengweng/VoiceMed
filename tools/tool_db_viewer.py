# tools/tool_db_viewer.py
import os
import sys
import sqlite3
import pandas as pd
import gradio as gr
import chromadb

# 🎯 系統路徑防線：確保能順利尋找根目錄
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
if project_root not in sys.path:
    sys.path.append(project_root)

# 定位資料庫實體路徑
CHROMA_PATH = os.path.join(project_root, "chroma_db")
SQLITE_PATH = os.path.join(CHROMA_PATH, "voicemed.sqlite3")

print(f"{SQLITE_PATH} and {os.path.exists(SQLITE_PATH)}")

def load_sqlite_data():
    """ 從 SQLite3 讀取完整的結構化封存庫資料 """
    if not os.path.exists(SQLITE_PATH):
        return pd.DataFrame([{"提示": "❌ 找不到 voicemed.sqlite3 檔案，請確認是否已執行灌庫。"}])
    try:
        with sqlite3.connect(SQLITE_PATH) as conn:
            query = "SELECT id, category, source_url, question, answer FROM qa_dataset ORDER BY created_at DESC"
            df = pd.read_sql_query(query, conn)
            if df.empty:
                return pd.DataFrame([{"提示": "ℹ️ SQLite3 資料表目前為空。"}])
            return df
    except Exception as e:
        return pd.DataFrame([{"錯誤": f"讀取 SQLite 失敗: {str(e)}"}])

def load_chroma_data():
    """ 從 ChromaDB 讀取完整的向量庫資料並扁平化整理為表格 """
    if not os.path.exists(CHROMA_PATH):
        return pd.DataFrame([{"提示": "❌ 找不到 chroma_db 資料夾，請確認是否已執行灌庫。"}])
    try:
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        # 獲取集合
        collection = client.get_collection(name="medical_qa")
        
        # 撈出所有向量資料 (不回傳特徵向量本身，只拿文字與Metadata以免表格爆炸)
        results = collection.get(include=["documents", "metadatas"])
        
        ids = results.get("ids", [])
        docs = results.get("documents", [])
        metadatas = results.get("metadatas", [])
        
        if not ids:
            return pd.DataFrame([{"提示": "ℹ️ ChromaDB 集合目前為空。"}])
            
        # 重新整理成漂亮的 Pandas 表格
        table_data = []
        for idx in range(len(ids)):
            meta = metadatas[idx] if metadatas[idx] else {}
            table_data.append({
                "Chroma_ID": ids[idx],
                "問題文本 (Document)": docs[idx],
                "醫療分類 (Category)": meta.get("category", "未知"),
                "來源網址/路舉": meta.get("source_url", "無"),
                "命中答案 (Answer)": meta.get("answer", "無")
            })
        return pd.DataFrame(table_data)
    except Exception as e:
        return pd.DataFrame([{"錯誤": f"讀取 ChromaDB 失敗，可能集合尚未建立。原因: {str(e)}"}])

def refresh_all():
    """ 重新讀取雙資料庫並回傳 """
    return load_sqlite_data(), load_chroma_data()

# ==========================================
# Gradio 介面佈局
# ==========================================
with gr.Blocks(theme=gr.themes.Soft(), title="醫療問答雙資料庫大圖鑑 Viewer") as demo:
    gr.Markdown("# 🔍 醫療問答雙資料庫數據視覺化大圖鑑")
    gr.Markdown("免安裝外部 Viewer，直接讀取本地 **SQLite3 實體封存庫** 與 **ChromaDB 語意向量庫** 的核心內容。")
    
    with gr.Row():
        refresh_btn = gr.Button("🔄 重新整理 / 載入最新數據", variant="primary")
        
    with gr.Tab("🗄️ SQLite3 結構化資料表"):
        gr.Markdown("### 📥 `voicemed.sqlite3` 內部資料儲存狀態")
        sqlite_table = gr.Dataframe(value=load_sqlite_data(), interactive=False, wrap=True)
        
    with gr.Tab("📊 ChromaDB 語意向量庫"):
        gr.Markdown("### 🧠 `chroma_db` (medical_qa 集合) 向量索引狀態")
        chroma_table = gr.Dataframe(value=load_chroma_data(), interactive=False, wrap=True)

    # 點擊重新整理事件
    refresh_btn.click(
        fn=refresh_all,
        inputs=None,
        outputs=[sqlite_table, chroma_table]
    )

if __name__ == "__main__":
    # 在本地 7865 端口啟動
    demo.launch(server_name="127.0.0.1", server_port=7865, share=False)
