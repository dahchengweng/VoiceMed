# test_pdf_to_json.py
import os
import json
import fitz  # 這是 PyMuPDF 的庫名，請確保已執行: pip install pymupdf
from app.services.ollama_qa_service import OllamaQaService
from app.services.opencc_service import OpenccService

def extract_text_from_pdf(pdf_path: str) -> str:
    """ 使用 PyMuPDF 提取 PDF 所有頁面的核心純文字 """
    try:
        text = ""
        with fitz.open(pdf_path) as doc:
            for page in doc:
                text += page.get_text()
        return text
    except Exception as e:
        print(f"   ❌ 讀取 PDF 失敗 ({os.path.basename(pdf_path)}): {e}")
        return ""

def process_pdf_folder(folder_name: str, base_dir: str, ollama_qa: OllamaQaService, opencc_service: OpenccService):
    """ 處理特定資料夾 (med 或 rehab) 下的所有 PDF，並即時儲存至對應的 JSON """
    src_folder_path = os.path.join(base_dir, "pdf_src", folder_name)
    output_dir = os.path.join(base_dir, "rag_dataset")
    os.makedirs(output_dir, exist_ok=True)
    
    # 🎯 輸出檔名對齊規格：med_pdfs.json 與 rehab_pdfs.json
    output_file_name = f"{folder_name}_pdfs.json"
    file_path = os.path.join(output_dir, output_file_name)
    
    print(f"\n==================================================")
    print(f"📂 正在掃描資料夾: {src_folder_path}")
    print(f"🎯 目標輸出檔案: {output_file_name}")
    print(f"==================================================")
    
    if not os.path.exists(src_folder_path):
        print(f"⚠️ 提示：找不到該資料夾路徑，跳過處理。")
        return

    # 撈出所有 .pdf 檔案
    pdf_files = [f for f in os.listdir(src_folder_path) if f.lower().endswith(".pdf")]
    
    if not pdf_files:
        print(f"ℹ️  該資料夾內沒有任何 PDF 檔案。")
        return
        
    print(f"🚀 找到 {len(pdf_files)} 個 PDF 文件，準備開始提取建庫...")

    for idx, pdf_name in enumerate(pdf_files, 1):
        pdf_path = os.path.join(src_folder_path, pdf_name)
        print(f"\n⚡ [{folder_name}] 進度: [{idx}/{len(pdf_files)}] 正在處理: {pdf_name}")
        
        # 🛡️ 【續傳防禦】：如果此 PDF 先前已經處理過，自動跳過
        if os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    check_data = json.load(f)
                existing_sources = [qa.get("source_url") for qa in check_data.get("qa_pairs", [])]
                if pdf_name in existing_sources:
                    print(f"   ⏭️  偵測到此 PDF 已存在於本地 JSON 中，自動跳過推論。")
                    continue
            except:
                pass

        # 1. 提取文字
        raw_text = extract_text_from_pdf(pdf_path)
        if not raw_text.strip():
            print("   ⚠️ PDF 內容提取為空，跳過此文件。")
            continue
            
        # 2. 預先進行 OpenCC 繁體與醫療詞彙洗滌
        clean_text = opencc_service.to_taiwan_traditional(raw_text)
        
        # 3. 呼叫解鎖版 OllamaQaService 生成問答集
        print(f"   🤖 提交大模型處理中（正在批量生成 4 組台灣繁體問答對）...")
        title_tag = f"PDF 文件: {pdf_name}"
        raw_qa_json = ollama_qa.generate_bulk_qa(title=title_tag, content=clean_text)
        
        # 4. 解析與即時寫入防線
        try:
            clean_qa_json = opencc_service.to_taiwan_traditional(raw_qa_json)
            raw_data = json.loads(clean_qa_json)
            
            current_pdf_qa = []
            if isinstance(raw_data, list):
                for qa in raw_data:
                    if isinstance(qa, dict):
                        # 再次校正欄位字體與術語
                        qa["question"] = opencc_service.to_taiwan_traditional(qa.get("question", ""))
                        qa["answer"] = opencc_service.to_taiwan_traditional(qa.get("answer", ""))
                        # 將 source_url 記錄為 PDF 檔案名稱，方便以後核對
                        qa["source_url"] = pdf_name
                        current_pdf_qa.append(qa)
                        
                print(f"   ✅ 成功生成 {len(raw_data)} 組『確切繁體』問答對。")
                
                # 🎯 【中斷容錯即時存檔策略】
                if current_pdf_qa:
                    existing_data = {
                        "category": f"{folder_name}_pdf_knowledge",
                        "title": f"{folder_name}科別 PDF 衛教知識庫",
                        "source_url": "本地 PDF 文件整合",
                        "qa_pairs": []
                    }
                    
                    if os.path.exists(file_path):
                        try:
                            with open(file_path, "r", encoding="utf-8") as f:
                                existing_data = json.load(f)
                        except:
                            pass
                            
                    existing_data["qa_pairs"].extend(current_pdf_qa)
                    
                    with open(file_path, "w", encoding="utf-8") as f:
                        json.dump(existing_data, f, ensure_ascii=False, indent=2)
                    print(f"   💾 [中斷容錯] 該文件生成的 QA 已即時同步至 {output_file_name}")
                    
        except Exception as e:
            print(f"   ❌ 解析大模型 JSON 失敗: {e}")

def main():
    # 初始化服務
    ollama_qa = OllamaQaService()
    opencc_service = OpenccService()
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # 分別處理 med 與 rehab 資料夾
    process_pdf_folder("med", base_dir, ollama_qa, opencc_service)
    process_pdf_folder("rehab", base_dir, ollama_qa, opencc_service)
    
    print("\n==================================================")
    print("🏁 [PDF 轉 JSON 工具] 所有本地衛教文件處理完畢！")
    print("==================================================")

if __name__ == "__main__":
    main()
