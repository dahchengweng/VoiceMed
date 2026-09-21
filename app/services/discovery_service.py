import requests
import urllib3
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from app.services.config_service import ConfigService

import warnings
from bs4 import XMLParsedAsHTMLWarning

# 關鍵優化：關閉 XML 被當作 HTML 解析時跳出的干擾警告
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class DiscoveryService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DiscoveryService, cls).__new__(cls)
            config = ConfigService()
            cls._instance.timeout = config.get("crawler.timeout", 120)
            cls._instance.headers = {
                'User-Agent': config.get("crawler.user_agent", "Mozilla/5.0")
            }
        return cls._instance

    def discover_links(self, list_url: str, match_pattern: str) -> list:
        """ 自動掃描列表頁面，抓取所有符合規則的文章網址 """
        discovered_urls = set()
        try:
            response = requests.get(list_url, headers=self.headers, timeout=self.timeout, verify=False)
            response.encoding = 'utf-8'
            
            if response.status_code != 200:
                print(f"⚠️ 無法讀取清單頁面: {list_url}，狀態碼: {response.status_code}")
                return []
                
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 撈出網頁內所有的超連結
            for a_tag in soup.find_all('a', href=True):
                href = a_tag['href']
                # 排除可能帶有相對路徑的網址，自動補全為絕對路徑
                full_url = urljoin(list_url, href)
                
                # 關鍵篩選：必須包含指定的 pattern (如 /article/)，且排除重複
                if match_pattern in full_url:
                    # 去除網址後方的參數 (如 ?utm_source=...) 保持乾淨
                    clean_url = full_url.split('?')[0].rstrip('/')
                    discovered_urls.add(clean_url)
                    
            return list(discovered_urls)
            
        except Exception as e:
            print(f"❌ 執行網址探索時發生異常: {str(e)}")
            return []
