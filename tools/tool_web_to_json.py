# tool_txt_web_to_json.py
import os
import json
from app.services.crawler_service import CrawlerService
from app.services.ollama_qa_service import OllamaQaService
from app.services.opencc_service import OpenccService  # 🎯 導入你的 OpenccService

def process_single_txt_file(txt_path: str, crawler_service: CrawlerService, ollama_service: OllamaQaService, opencc_service: OpenccService):
    """ 處理單一 txt 檔案的爬取與 QA 生成，並強制執行 OpenCC 完全繁體轉換 """
    base_name = os.path.basename(txt_path)
    category = os.path.splitext(base_name)[0]
    
    print(f"\n==================================================")
    print(f"📂 正在處理分類文字檔: {base_name} --> 識別分類為: 【{category}】")
    print(f"==================================================")

    urls = []
    with open(txt_path, "r", encoding="utf-8") as f:
        for line in f:
            clean_line = line.strip()
            if clean_line and not clean_line.startswith("#"):
                urls.append(clean_line)
                
    if not urls:
        print(f"ℹ️  {base_name} 檔案內容為空，跳過。")
        return

    print(f"🔗 成功載入 {len(urls)} 個目標網址，準備開始爬取...")
    all_qa_pairs = []

    for idx, url in enumerate(urls, 1):
        print(f"\n⚡ [{category}] 專案進度: [{idx}/{len(urls)}] 正在抓取: {url}")
        
        article_data = crawler_service.fetch_article(url)
        
        if "error" in article_data:
            print(f"   ❌ 抓取失敗: {article_data['error']}")
            continue
            
        title = article_data.get("title", "未命名文章")
        content = article_data.get("content", "")
        
        if not content.strip():
            print("   ⚠️ 核心內文為空，跳過此網址...")
            continue
            
        # 🎯 【防線一】：將爬蟲撈到的網頁內容先做一次台灣繁體在地化術語洗禮
        title = opencc_service.to_taiwan_traditional(title)
        content = opencc_service.to_taiwan_traditional(content)
        
        print(f"   📝 成功讀取標題: {title}")
        print(f"   🤖 正在呼叫本地 Ollama 生成台灣醫學繁體 Q&A...")
        
        raw_qa_json = ollama_service.generate_bulk_qa(title=title, content=content)
        
        try:
            # 🎯 【防線二】：確保大模型吐出的字串是 100% 台灣繁體
            clean_qa_json = opencc_service.to_taiwan_traditional(raw_qa_json)
            raw_data = json.loads(clean_qa_json)
            
            if isinstance(raw_data, list):
                for qa in raw_data:
                    if isinstance(qa, dict):
                        # 強制將欄位內容再次洗滌，確保無漏網之魚
                        qa["question"] = opencc_service.to_taiwan_traditional(qa.get("question", ""))
                        qa["answer"] = opencc_service.to_taiwan_traditional(qa.get("answer", ""))
                        qa["source_url"] = url
                        all_qa_pairs.append(qa)
                print(f"   ✅ 成功解析陣列格式，生成 {len(raw_data)} 組繁體問答對！")
                
            elif isinstance(raw_data, dict):
                possible_keys = ["qa_pairs", "qa", "pairs", "data"]
                found_list = False
                
                for k in possible_keys:
                    if k in raw_data and isinstance(raw_data[k], list):
                        for qa in raw_data[k]:
                            if isinstance(qa, dict):
                                qa["question"] = opencc_service.to_taiwan_traditional(qa.get("question", ""))
                                qa["answer"] = opencc_service.to_taiwan_traditional(qa.get("answer", ""))
                                qa["source_url"] = url
                                all_qa_pairs.append(qa)
                        print(f"   ✅ 成功自物件之鍵值 ['{k}'] 中解出繁體陣列！")
                        found_list = True
                        break
                
                if not found_list:
                    if "question" in raw_data and "answer" in raw_data:
                        raw_data["question"] = opencc_service.to_taiwan_traditional(raw_data.get("question", ""))
                        raw_data["answer"] = opencc_service.to_taiwan_traditional(raw_data.get("answer", ""))
                        raw_data["source_url"] = url
                        all_qa_pairs.append(raw_data)
                        print(f"   ✅ 成功解析單一物件格式，生成 1 組繁體問答對！")
            
        except Exception as e:
            print(f"   ❌ 解析模型回傳的 JSON 失敗，錯誤: {e}")

    if all_qa_pairs:
        output_dir = "rag_dataset"
        os.makedirs(output_dir, exist_ok=True)
        file_path = os.path.join(output_dir, f"{category}.json")
        
        existing_data = {"category": category, "title": f"{category}綜合衛教知識庫", "source_url": f"{base_name} 來源", "qa_pairs": []}
        if os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    existing_data = json.load(f)
            except Exception:
                pass

        existing_data["qa_pairs"].extend(all_qa_pairs)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(existing_data, f, ensure_ascii=False, indent=2)
            
        print(f"\n🎉 成功！科別【{category}】共 {len(all_qa_pairs)} 筆『確切繁體』問答成功同步至: {file_path}")

def main():
    crawler_service = CrawlerService()
    ollama_service = OllamaQaService()
    opencc_service = OpenccService() # 啟動單例
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    links_dir = os.path.join(base_dir, "links")
    
    if not os.path.exists(links_dir):
        print(f"❌ 錯誤：找不到存放網址清單的【{links_dir}】資料夾！")
        return
        
    txt_files = [os.path.join(links_dir, f) for f in os.listdir(links_dir) if f.endswith(".txt")]
    for txt_path in txt_files:
        process_single_txt_file(txt_path, crawler_service, ollama_service, opencc_service)

if __name__ == "__main__":
    main()
