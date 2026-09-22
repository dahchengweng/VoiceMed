# app/services/ollama_qa_service.py
import requests
import json
import time
import re
from app.services.config_service import ConfigService
from app.services.opencc_service import OpenccService
from app.services.log_service import LogService

class OllamaQaService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(OllamaQaService, cls).__new__(cls)
            config = ConfigService()
            cls._instance.api_url = config.get("ollama.api_url", "http://localhost:11434/api/generate")
            cls._instance.model_name = config.get("ollama.model_name", "qwen2.5:7b-instruct-q4_K_M")
            cls._instance.timeout = config.get("ollama.timeout", 120)
            cls._instance.opencc = OpenccService()
            cls._instance.log = LogService()
            cls._instance.log.info(f"[OllamaQaService] 長文切片整合版初始化成功。模型: {cls._instance.model_name}")
        return cls._instance

    def _split_text_into_chunks(self, text: str, max_chars=1500) -> list:
        """ 將過長的文本以句號或換行切成小區塊，防止大模型上下文視窗爆炸與輸出斷頭 """
        if len(text) <= max_chars:
            return [text]
            
        chunks = []
        current_chunk = ""
        # 依換行、句號或分號切割文字
        sentences = re.split(r'(\n|。|；)', text)
        
        for part in sentences:
            if len(current_chunk) + len(part) > max_chars:
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())
                current_chunk = part
            else:
                current_chunk += part
                
        if current_chunk.strip():
            chunks.append(current_chunk.strip())
        return chunks

    def generate_bulk_qa(self, title: str, content: str) -> str:
        """ 
        強效批量問答集生成接口：
        融合長文切片(Text Chunking)技術、Markdown 語法約束與後處理正則強制撈取 JSON List，
        徹底解決 7B 模型生成長 JSON 時斷頭與 Expecting value char 0 的天險問題。
        """
        # 1. 執行長文切片判定 (預設超過 1500 字即啟動防線)
        chunks = self._split_text_into_chunks(content, max_chars=1500)
        
        if len(chunks) > 1:
            self.log.info(f"[OllamaQaService] 📊 偵測到內文長度達 {len(content)} 字，自動切分為 {len(chunks)} 個區塊，開啟併行榨取防線...")
            
        final_qa_list = []
        
        # 2. 逐一區塊進行推論生成
        for c_idx, chunk in enumerate(chunks, 1):
            # 🎯 動態調整題目產出配額：如果是單一短文就全力拼你要求的 10 題；如果切片了就均分，避免輸出爆量被截斷
            target_count = 10 if len(chunks) == 1 else max(2, 10 // len(chunks))
            
            # 生成範例格式字串（依據 target_count 動態暗示）
            example_format = "\n".join([f'          {{"question": "民眾常見問題{i}？", "answer": "口語化的溫暖回答{i}"}},' for i in range(1, min(3, target_count + 1))])

            prompt = f"""
            你是一位台灣權威的精神科與復健科醫療助理。
            請根據下方提供的衛教文章片段（區塊 {c_idx}/{len(chunks)}），為『前台語音問答機器人』精煉出『剛好 {target_count} 個』不同的民眾常見問答對（Q&A）。
            
            【嚴格數量與格式規範】：
            1. 請一定要生成『{target_count} 個』問答對，絕對不要只生成 1 個！
            2. 請將生成的 {target_count} 個問答對組成一個 JSON 陣列（List），並包裹在標準的 ```json 和 ``` 標籤之內。
            
            【重要語音對齊防線】：
            1. 答案必須口語化、溫慢且充滿同理心，適合直接用語音念給長輩或病患聽，每題答案控制在 100 字以內。
            2. 請完全使用台灣醫療習慣術語（例如：身心科、精神科、物理治療、復健科、健保、自費）。

            【輸出範例格式】：
            ```json
            [
    {example_format}
            ]
            ```

            文章標題：{title}
            文章內文片段：
            {chunk}
            """

            payload = {
                "model": self.model_name,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3, # 遵循您的設定，保持高度結構穩定
                    "num_predict": 2048
                }
            }

            max_retries = 10 # 遵循您的設定
            chunk_success = False
            
            for attempt in range(1, max_retries + 1):
                try:
                    self.log.info(f"[OllamaQaService] [區塊 {c_idx}/{len(chunks)}] 正在發送自由格式批量 QA 推論... (嘗試: {attempt}/{max_retries})")
                    response = requests.post(self.api_url, json=payload, timeout=self.timeout)
                    
                    if response.status_code == 200:
                        raw_response = response.json().get("response", "").strip()
                        
                        if not raw_response:
                            time.sleep(2)
                            continue
                        
                        # 🎯 後處理防線：利用正規表達式切出 ```json ... ``` 內部的陣列字串
                        json_block_match = re.search(r'```json\s*([\s\S]*?)\s*```', raw_response)
                        
                        if json_block_match:
                            extracted_json = json_block_match.group(1).strip()
                        else:
                            array_match = re.search(r'(\[[\s\S]*\])', raw_response)
                            extracted_json = array_match.group(1).strip() if array_match else raw_response
                        
                        # 先洗過繁體，以防簡體字元造成 json 解析亂碼
                        clean_extracted_json = self.opencc.to_taiwan_traditional(extracted_json)
                        
                        try:
                            test_data = json.loads(clean_extracted_json)
                            if isinstance(test_data, list) and len(test_data) > 0:
                                final_qa_list.extend(test_data)
                                self.log.info(f"[OllamaQaService]  [區塊 {c_idx}] 🎉 成功提取到包含 {len(test_data)} 組問答的 JSON 陣列。")
                                chunk_success = True
                                break
                            else:
                                self.log.warning(f"[OllamaQaService] ⚠️ 提取內容非陣列或空，觸發重試...")
                        except Exception as parse_err:
                            self.log.warning(f"[OllamaQaService] ⚠️ JSON 解析失敗: {parse_err}，準備重試...")
                            
                        time.sleep(2)
                    else:
                        time.sleep(2)
                except Exception as e:
                    self.log.error(f"[OllamaQaService] ❌ 區塊 {c_idx} 異常: {str(e)}")
                    time.sleep(2)
            
            if not chunk_success:
                self.log.error(f"[OllamaQaService] 🚨 [區塊 {c_idx}] 歷經 10 次重試皆宣告失敗，為避免卡死，跳過此碎片區塊。")

        # 3. 把所有區塊合併後的大陣列轉回 JSON 字串輸出
        if final_qa_list:
            self.log.info(f"[OllamaQaService] 🏁 文章全數榨取完畢！累計收錄 {len(final_qa_list)} 組完美的繁體問答集。")
            return json.dumps(final_qa_list, ensure_ascii=False)
            
        return "[]"
