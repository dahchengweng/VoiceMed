import requests
import json
import time
from app.services.config_service import ConfigService
from app.services.opencc_service import OpenccService
from app.services.log_service import LogService

class OllamaService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(OllamaService, cls).__new__(cls)
            
            # 1. 初始化全域設定單例
            config = ConfigService()
            cls._instance.api_url = config.get("ollama.api_url", "http://localhost:11434/api/generate")
            cls._instance.model_name = config.get("ollama.model_name", "qwen2.5:7b-instruct-q4_K_M")
            cls._instance.timeout = config.get("ollama.timeout", 60)
            
            # 2. 載入簡繁轉換與日誌逃逸單例
            cls._instance.opencc = OpenccService()
            cls._instance.log = LogService()
            
            cls._instance.log.info(f"[OllamaService] 單例初始化成功。目標模型: {cls._instance.model_name}")
        return cls._instance

    def generate_qa(self, title: str, content: str) -> str:
        """ 
        讓本地大模型根據衛教文章精煉口語化問答對。
        具備 Ollama JSON Mode、OpenCC 台灣繁體在地化與 3 次失敗自動重試日誌記錄。
        """
        prompt = f"""
        你是一位台灣專業的精神科與復健科助理。
        請根據以下提供的衛教文章，為『前台語音對話機器人』設計 3 到 5 個常見的民眾問答集（Q&A）。
        
        【重要語音規範】：
        1. 答案必須簡短、口語化、溫暖，適合直接用語音唸給病患聽（每題答案控制在 80 字以內）。
        2. 請使用台灣醫療習慣用語（例如：身心科、物理治療、復健）。
        3. 請嚴格以下列 JSON 格式回傳，不要有任何額外的引言、 Markdown 語法或解釋文字：
        [
          {{
            "question": "病患可能會問的問題？",
            "answer": "口語化的溫暖回答"
          }}
        ]

        文章標題：{title}
        文章內文：
        {content}
        """

        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            # 強制啟動 Ollama 官方原生 JSON 模式
            "format": "json",
            "options": {
                "temperature": 0.3,
                "num_predict": 1024  # 擴大 Token 上限，防範 JSON 遭到截斷
            }
        }

        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                self.log.info(f"[OllamaService] 正在發送推論請求... (嘗試次數: {attempt}/{max_retries})")
                
                response = requests.post(self.api_url, json=payload, timeout=self.timeout)
                
                if response.status_code == 200:
                    raw_response = response.json().get("response", "").strip()
                    
                    # 診斷點：防範本地伺服器因硬體過載回傳空字串 (char 0 錯誤)
                    if not raw_response or raw_response == "":
                        self.log.warning(f"[OllamaService] ⚠️ 偵測到模型吐出空字串 (Char 0 錯誤)。硬體可能瞬間過載，歇息 2 秒後重試...")
                        time.sleep(2)
                        continue
                    
                    # 順利獲取內容，立即啟動 OpenCC 簡轉台灣醫學繁體
                    self.log.info(f"[OllamaService] 成功獲取模型回應，開始進行 OpenCC 臺灣繁體在地化術語轉換...")
                    traditional_response = self.opencc.to_taiwan_traditional(raw_response)
                    
                    return traditional_response
                else:
                    self.log.error(f"[OllamaService] ❌ 伺服器回傳狀態碼錯誤: {response.status_code}，進行重試...")
                    time.sleep(2)
                    
            except requests.exceptions.Timeout:
                self.log.error(f"[OllamaService] ❌ 呼叫本地大模型超時 (Timeout: {self.timeout}秒)！觸發過載保護重試...")
                time.sleep(3)
            except Exception as e:
                self.log.error(f"[OllamaService] ❌ 網路連線或推論底層異常: {str(e)}，進行重試...")
                time.sleep(2)
                
        # 3 次全面失敗後的安全降級防禦機制，回傳空 JSON 陣列字串，確保上層 Controller 不崩潰
        self.log.error(f"[OllamaService] 🚨 連續嘗試 {max_retries} 次均未能成功取得模型回應，對該文章啟動降級拋棄機制。")
        return "[]"
