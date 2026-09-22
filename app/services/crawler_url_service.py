# app/services/crawler_url_service.py
import requests
from bs4 import BeautifulSoup
from app.services.log_service import LogService

class CrawlerUrlService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(CrawlerUrlService, cls).__new__(cls)
            cls._instance.log = LogService()
            # 設定模擬瀏覽器的 Header，防止被網站阻擋
            cls._instance.headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            cls._instance.log.info("[CrawlerUrlService] 網頁文字精煉爬蟲單例初始化成功。")
        return cls._instance

    def extract_clean_text(self, url: str) -> dict:
        """
        核心功能：給予一個 URL，撈出裡面的文字並完全去除 HTML 標籤與雜質
        回傳格式: {"title": "文章標題", "content": "純文字內文"} 或 {"error": "錯誤訊息"}
        """
        try:
            self.log.info(f"[CrawlerUrlService] 開始抓取網頁: {url}")
            response = requests.get(url, headers=self.headers, timeout=20)
            
            # 強制設定為 utf-8 編碼，防止台灣網站的中文字體變亂碼
            response.encoding = 'utf-8'
            
            if response.status_code != 200:
                return {"error": f"網頁連線失敗，狀態碼: {response.status_code}"}
                
            # 使用 BeautifulSoup 解析 HTML
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 🎯 【精煉防線】：剔除網頁上不屬於內文的雜質標籤（如廣告、選單、樣式檔）
            for element in soup(["script", "style", "nav", "footer", "header", "iframe", "noscript"]):
                element.decompose()
                
            # 1. 提取標題
            title = ""
            if soup.title and soup.title.string:
                title = soup.title.string.strip()
            # 如果有大標題 h1 則優先做為更乾淨的標題
            h1_tag = soup.find('h1')
            if h1_tag:
                title = h1_tag.get_text().strip()
                
            if not title:
                title = "未命名文章"
                
            # 2. 提取內文（撈出所有段落文字）
            # 優先嘗試常見的內文容器，若找不到則抓取整個 body 內文
            article_body = soup.find(['article', 'main', '.content', '.post-content'])
            if not article_body:
                article_body = soup.body
                
            if not article_body:
                return {"error": "無法定位網頁的 Body 區塊"}
                
            # 取得純文字並清理多餘的空白換行
            lines = (line.strip() for line in article_body.get_text().splitlines())
            chunks = (phrase for line in lines for phrase in line.split("  "))
            clean_content = "\n".join(chunk for chunk in chunks if chunk)
            
            return {
                "title": title,
                "content": clean_content
            }
            
        except Exception as e:
            self.log.error(f"[CrawlerUrlService] 抓取網頁發生異常 ({url}): {str(e)}")
            return {"error": f"發生異常: {str(e)}"}
