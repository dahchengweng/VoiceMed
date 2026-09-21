import requests
import urllib3
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from app.services.config_service import ConfigService

# 關鍵修正：停用 SSL 未經驗證的警告訊息，保持主控台乾淨
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class CrawlerService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(CrawlerService, cls).__new__(cls)
            config = ConfigService()
            cls._instance.timeout = config.get("crawler.timeout", 120)
            cls._instance.headers = {
                'User-Agent': config.get("crawler.user_agent", "Mozilla/5.0")
            }
        return cls._instance

    def fetch_article(self, url: str) -> dict:
        """ 抓取網頁並依據不同網域解析標題與核心衛教內文 """
        try:
            # 關鍵修正：加入 verify=False 繞過台灣政府網站的 GCA 憑證驗證問題
            response = requests.get(
                url, 
                headers=self.headers, 
                timeout=self.timeout, 
                verify=False
            )
            response.encoding = 'utf-8'
            
            if response.status_code != 200:
                return {"error": f"無法讀取網頁，狀態碼: {response.status_code}"}
                
            soup = BeautifulSoup(response.text, 'html.parser')
            domain = urlparse(url).netloc
            
            if "health99.hpa.gov.tw" in domain:
                return self._parse_health99(soup, url)
            elif "wellbeing.mohw.gov.tw" in domain:
                return self._parse_wellbeing(soup, url)
            else:
                return self._parse_generic(soup, url)
                
        except Exception as e:
            return {"error": str(e)}

    def _parse_health99(self, soup, url: str) -> dict:
        """ 國民健康署 - 健康九九+ 專用解析 """
        title_el = soup.find('h2', class_='title') or soup.find('h1') or soup.find('h2')
        title = title_el.get_text(strip=True) if title_el else "未命名健康九九文章"
        
        content_div = soup.find('div', class_='article-content') or soup.find('div', class_='content')
        if content_div:
            paragraphs = [p.get_text(strip=True) for p in content_div.find_all(['p', 'span'])]
        else:
            paragraphs = [p.get_text(strip=True) for p in soup.find_all('p')]
            
        content = "\n".join([p for p in paragraphs if p])
        return {"title": title, "content": content, "url": url}

    def _parse_wellbeing(self, soup, url: str) -> dict:
        """ 衛福部 - 心快活心理健康平台 (含文章與課程頁面) 專用解析 """
        title_el = soup.find('h2') or soup.find('h1') or soup.find('title')
        title = title_el.get_text(strip=True) if title_el else "未命名心快活內容"
        
        # 移除可能夾帶的後綴字眼
        if "心快活" in title and ("-" in title or "|" in title):
            title = title.replace("心快活心理健康學習平台", "").replace("-", "").replace("|", "").strip()
        
        content_div = soup.find('div', class_='article-text') or soup.find('div', id='main-content') or soup.find('article')
        
        if content_div:
            paragraphs = [p.get_text(strip=True) for p in content_div.find_all(['p', 'td', 'span'])]
        else:
            paragraphs = [p.get_text(strip=True) for p in soup.find_all('p')]
            
        clean_paragraphs = [
            p for p in paragraphs 
            if p and "JavaScript" not in p and "瀏覽器不支援" not in p
        ]
        
        content = "\n".join(clean_paragraphs)
        return {"title": title, "content": content, "url": url}

    def _parse_generic(self, soup, url: str) -> dict:
        title = soup.find('h1').get_text(strip=True) if soup.find('h1') else "未命名文章"
        paragraphs = [p.get_text(strip=True) for p in soup.find_all('p')]
        content = "\n".join([p for p in paragraphs if p])
        return {"title": title, "content": content, "url": url}
