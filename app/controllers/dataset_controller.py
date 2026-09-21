import json
import re
from app.services.crawler_service import CrawlerService
from app.services.ollama_service import OllamaService
from app.services.log_service import LogService
from app.models.qa_model import QADataset, QAItem

class DatasetController:
    def __init__(self):
        # 串接所有底層的 Singleton 服務，並同步加載日誌單例
        self.crawler = CrawlerService()
        self.ollama = OllamaService()
        self.log = LogService()

    def build_qa_dataset(self, url: str, category: str) -> dict:
        """ 串接爬蟲與 LLM 商業邏輯，具備全自動多元 JSON 結構適應、強型別校驗與全自動日誌追蹤 """
        self.log.info(f"[Controller] 開始處理流水線管道任務 -> 分類: {category} | 網址: {url}")
        
        # 1. 調度爬蟲服務抓取網頁
        article_data = self.crawler.fetch_article(url)
        if "error" in article_data:
            error_msg = f"底層爬蟲連線或解析失敗: {article_data['error']}"
            self.log.error(f"[Controller] ❌ 網址 {url} 於爬蟲階段中斷。原因: {error_msg}")
            return {"status": "error", "message": error_msg}

        self.log.info(f"[Controller] 成功爬取網頁內容，標題: 『{article_data['title']}』，字數: {len(article_data['content'])} 字。")

        # 2. 調度 Ollama 服務生成問答集
        self.log.info(f"[Controller] 正在發送請求至本地 Ollama 大模型進行精煉 (Model: {self.ollama.model_name})...")
        raw_qa_json = self.ollama.generate_qa(article_data["title"], article_data["content"])
        
        # 3. 超級清洗與多元結構適應機制
        try:
            clean_json = raw_qa_json.strip()
            
            # 剃除 Markdown 區塊包裝標籤
            clean_json = re.sub(r'^```(?:json)?\s*', '', clean_json, flags=re.IGNORECASE)
            clean_json = re.sub(r'\s*```$', '', clean_json).strip()
            
            # 將字串反序列化為 Python 原始資料結構
            parsed_data = json.loads(clean_json)
            normalized_list = []
            
            # 核心適應邏輯 A：如果模型吐出標準的 list -> 直接採用
            if isinstance(parsed_data, list):
                normalized_list = parsed_data
                self.log.info(f"[Controller] 成功識別 LLM 輸出為標準 JSON 陣列，內含 {len(normalized_list)} 個原始物件。")
                
            # 核心適應邏輯 B：如果模型吐出 dict (大括號物件)
            elif isinstance(parsed_data, dict):
                self.log.warning(f"[Controller] ⚠️ 偵測到 LLM 輸出為大括號物件而非標準陣列，啟動結構自適應修復機制。")
                
                # 情況一：檢查物件內部有沒有隱藏的陣列欄位 (例如 "qa_pairs", "qa", "data")
                found_array = False
                for key, val in parsed_data.items():
                    if isinstance(val, list):
                        normalized_list = val
                        found_array = True
                        self.log.info(f"[Controller] 🎯 自適應成功：於物件鍵值 『{key}』 內挖出核心問答陣列，共 {len(normalized_list)} 筆。")
                        break
                
                # 情況二：如果自身就是一個獨立的單一問答物件 {"question": ..., "answer": ...}
                if not found_array:
                    if "question" in parsed_data and "answer" in parsed_data:
                        normalized_list = [parsed_data]
                        self.log.info(f"[Controller] 🎯 自適應成功：該物件本身為單一獨立問答對結構。")
            
            if not normalized_list:
                error_msg = f"LLM 輸出結構無法被解析適應。收到型態為: {type(parsed_data)}。"
                self.log.error(f"[Controller] ❌ 結構對齊失敗！網址: {url}。模型原始回傳摘要: {clean_json[:150]}...")
                return {"status": "error", "message": error_msg}
            
            # 4. 強型別 Pydantic 驗證與數據清洗
            qa_pairs = []
            for item in normalized_list:
                if isinstance(item, dict):
                    q = item.get("question", "").strip()
                    a = item.get("answer", "").strip()
                    if q and a:
                        qa_pairs.append(QAItem(question=q, answer=a))
            
            if not qa_pairs:
                error_msg = "經結構適應後，未發現任何有效的 question 與 answer 資料對。"
                self.log.error(f"[Controller] ❌ 資料清洗失敗！網址: {url}。清洗後的列表不含合法問答對欄位。")
                return {"status": "error", "message": error_msg}
            
            # 5. 封裝大模型
            dataset = QADataset(
                source_url=url,
                category=category,
                title=article_data["title"],
                qa_pairs=qa_pairs
            )
            
            self.log.info(f"[Controller] 🎉 任務校驗完美通過！成功提煉出 {len(qa_pairs)} 組語音問答對。")
            
            try:
                return {"status": "success", "data": dataset.model_dump()}
            except AttributeError:
                return {"status": "success", "data": dataset.dict()}
            
        except json.JSONDecodeError as je:
            error_msg = f"JSON 解碼底層失敗。錯誤位置: {str(je)}。"
            self.log.error(f"[Controller] ❌ JSON 解析崩潰！網址: {url}。")
            self.log.error(f"[Controller] 💥 模型回傳之異常原始內容如下：\n{raw_qa_json}")
            return {"status": "error", "message": error_msg}
            
        except Exception as e:
            error_msg = f"流水線處理發生未知異常: {str(e)}"
            self.log.error(f"[Controller] ❌ 發生非預期系統異常。原因: {str(e)}")
            return {"status": "error", "message": error_msg}
