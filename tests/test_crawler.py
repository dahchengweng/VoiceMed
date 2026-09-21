import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.crawler_service import CrawlerService

def test_crawler():
    crawler = CrawlerService()
    # 這裡放一個你想測試的實際衛教網址
    test_url = "https://hpa.gov.tw" 
    print(f"正在測試爬取網址: {test_url}...")
    
    result = crawler.fetch_article(test_url)
    
    print("\n--- 測試結果 ---")
    if "error" in result:
        print("失敗:", result["error"])
    else:
        print("標題:", result["title"])
        print("內文前 100 字:", result["content"][:100], "...")
        
if __name__ == "__main__":
    test_crawler()
