# tool_weblink_to_json.py
import os
import json
from app.services.crawler_url_service import CrawlerUrlService  # 🎯 導入我們剛剛寫的新核心
from app.services.ollama_qa_service import OllamaQaService
from app.services.opencc_service import OpenccService

def process_single_txt_file(txt_path: str, crawler_service: CrawlerUrlService, ollama_service: OllamaQaService, opencc_service: OpenccService):
    """ 讀取包含連結的文字檔，逐一爬取網頁、清洗、透過 Ollama 生成問答，並即時儲存 """
    base_name = os.path.basename(txt_path)
    
    # 🎯 核心規格對齊：從文字檔名稱提取科別分類 (例如 med_link.txt -> med_link)
    category = os.path.splitext(base_name)[0]
    
    print(f"\n==================================================")
    print(f"📂 正在處理連結文字檔: {base_name} --> 識別分類為: 【{category}】")
    print(f"==================================================")

    # 1. 讀取文字檔裡的所有網址
    urls = []
    with open(txt_path, "r", encoding="utf-8") as f:
        for line in f:
            clean_line = line.strip()
            # 跳過空行與註解行
            if clean_line and not clean_line.startswith("#"):
                urls.append(clean_line)
                
    if not urls:
        print(f"ℹ️  {base_name} 檔案內容為空，跳過。")
        return

    print(f"🔗 成功載入 {len(urls)} 個目標網頁連結，準備開始精煉爬取...")
    
    output_dir = "rag_dataset"
    os.makedirs(output_dir, exist_ok=True)
    file_path = os.path.join(output_dir, f"{category}.json")

    # 2. 循環爬取與問答集生成
    for idx, url in enumerate(urls, 1):
        print(f"\n⚡ [{category}] 專案進度: [{idx}/{len(urls)}] 正在抓取: {url}")
        
        # 🛡️ 【續傳防禦】：如果該網址先前已經成功做過，直接跳過，無痛續傳
        if os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    check_data = json.load(f)
                existing_urls = [qa.get("source_url") for qa in check_data.get("qa_pairs", [])]
                if url in existing_urls:
                    print(f"   Skip ⏭️  偵測到此網頁網址已存在於本地 JSON 中，自動跳過。")
                    continue
            except:
                pass

        # 呼叫我們的精煉爬蟲撈出純文字
        article_data = crawler_service.extract_clean_text(url)
        
        if "error" in article_data:
            print(f"   ❌ 網頁抓取失敗: {article_data['error']}")
            continue
            
        title = article_data.get("title", "未命名文章")
        content = article_data.get("content", "")
        
        if not content.strip():
            print("   ⚠️ 網頁精煉後核心內文為空，跳過此網址...")
            continue
            
        # 進行 OpenCC 第一道台灣正體與醫療詞彙清洗
        title = opencc_service.to_taiwan_traditional(title)
        content = opencc_service.to_taiwan_traditional(content)
        
        print(f"   📝 成功讀取並去標籤！標題: {title} (內文共 {len(content)} 字)")
        print(f"   🤖 正在呼叫本地 Ollama 生成台灣醫學繁體問答集...")
        
        # 呼叫我們最強的解鎖版批量問答生成
        raw_qa_json = ollama_service.generate_bulk_qa(title=title, content=content)
        
        try:
            # 進行 OpenCC 第二道防線校正，確保完全符合繁體 JSON
            clean_qa_json = opencc_service.to_taiwan_traditional(raw_qa_json)
            raw_data = json.loads(clean_qa_json)
            
            current_link_qa = []
            if isinstance(raw_data, list):
                for qa in raw_data:
                    if isinstance(qa, dict):
                        qa["question"] = opencc_service.to_taiwan_traditional(qa.get("question", ""))
                        qa["answer"] = opencc_service.to_taiwan_traditional(qa.get("answer", ""))
                        qa["source_url"] = url
                        current_link_qa.append(qa)
                        
                print(f"   ✅ 成功生成 {len(raw_data)} 組『確切繁體』問答對。")
                
                # 🎯 【中斷容錯即時存檔防線】每成功處理完一個網址就寫入硬碟
                if current_link_qa:
                    existing_data = {
                        "category": category, 
                        "title": f"{category}網頁精煉衛教知識庫", 
                        "source_url": f"{base_name} 清單來源", 
                        "qa_pairs": []
                    }
                    
                    if os.path.exists(file_path):
                        try:
                            with open(file_path, "r", encoding="utf-8") as f:
                                existing_data = json.load(f)
                        except:
                            pass

                    # 追加寫入
                    existing_data["qa_pairs"].extend(current_link_qa)
                    
                    with open(file_path, "w", encoding="utf-8") as f:
                        json.dump(existing_data, f, ensure_ascii=False, indent=2)
                    print(f"   💾 [中斷容錯] 本網頁的 QA 已即時追加至 {category}.json")
            
        except Exception as e:
            print(f"   ❌ 解析模型回傳的 JSON 失敗，錯誤: {e}")

def main():
    # 初始化所有服務
    crawler_service = CrawlerUrlService()
    ollama_service = OllamaQaService()
    opencc_service = OpenccService()
    
    # 🔍 定位專案根目錄下的 links 資料夾
    base_dir = os.path.dirname(os.path.abspath(__file__))
    links_dir = os.path.join(base_dir, "links")
    
    if not os.path.exists(links_dir):
        print(f"❌ 錯誤：找不到存放網址清單的【{links_dir}】資料夾！")
        return
        
    # 撈出 links/ 下所有以 _link.txt 結尾的清單檔案
    txt_files = [
        os.path.join(links_dir, f) 
        for f in os.listdir(links_dir) 
        if f.endswith(".txt") and "_link" in f
    ]
    
    if not txt_files:
        print(f"⚠️ 在【{links_dir}】資料夾下沒有找到任何以 '_link.txt' 結尾的網址清單檔。")
        return
        
    print(f"🚀 系統偵測到有 {len(txt_files)} 個網頁連結清單待處理...")
    
    for txt_path in txt_files:
        process_single_txt_file(txt_path, crawler_service, ollama_service, opencc_service)
        
    print("\n==================================================")
    print("🏁 [網頁連結轉 JSON 工具] 所有文章清單皆已自動精煉完畢！")
    print("==================================================")

if __name__ == "__main__":
    main()
