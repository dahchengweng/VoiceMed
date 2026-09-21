# app/services/steering_prompt_service.py
import requests
from app.services.config_service import ConfigService
from app.services.log_service import LogService

class SteeringPromptService:
    """
    🤖 Ollama 柔性話題引導特化服務 (Service)。
    專職管理繁體中文拘束提示詞，並與本地大模型通訊，徹底隔離字串干擾。
    """
    def __init__(self):
        self.config = ConfigService()
        self.log = LogService()
        self.ollama_url = self.config.get("ollama.api_url", "http://localhost:11434/api/generate")
        self.llm_name = self.config.get("ollama.model_name", "qwen2.5:7b-instruct-q4_K_M")

    def generate_steering_response(self, patient_text: str, conversation_context: str) -> str:
        """ 強迫本地大模型 100% 只能用台灣中性尊稱與純繁體中文回答 """
        system_prompt = """
        你是一位在台灣專業精神科（身心科）與復健科診所服務的『前台親切護理小幫手』。
        目前病合匹配失敗，請柔性將話題引導回診所業務。
        
        【🚨 最嚴格中性尊稱與格式防線】：
        1. 稱呼病患時，請一律使用『您』、『這位朋友』、『大哥』或『大姐』等中性尊稱。嚴禁叫對方「阿姨」或「叔叔」！
        2. 你必須『百分之百完全使用台灣繁體中文』回答！嚴禁夾雜任何英文單字或拼音（例如絕對不能出現 Shoulder、tension 等字眼）。
        3. 你的回答必須『直接是護理師要對病患說的話』，字數嚴格控制在 80 字以內，語氣溫柔有同理心。

        【您的引導任務】：
        - 先溫暖關心病患不舒服的感受，隨後柔性引導回診所主治專長。
        - 診所專長：五十肩、肩頸痠痛、落枕、腰背痛、運動傷害、膝蓋退化、失眠困擾、焦慮緊繃。
        """
        
        payload = {
            "model": self.llm_name,
            "prompt": f"{system_prompt}\n\n[對話紀錄]:\n{conversation_context}\n\n👵 病患當前最新發問：{patient_text}\n🤖 護理小幫手暖心導引回答：",
            "stream": False,
            "options": {"temperature": 0.2, "top_p": 0.7}
        }
        
        try:
            response = requests.post(self.ollama_url, json=payload, timeout=60)
            if response.status_code == 200:
                return response.json().get("response", "").strip().replace('"', '').replace("'", "")
            return "您好，身體關節不舒服或是最近睡不好，都可以隨時告訴我，讓我們護理師一起陪您面對哦。"
        except Exception as e:
            self.log.error(f"[SteeringService] ❌ 呼叫本地 Ollama 發生異常: {e}")
            return "您好，如果您有肌肉痠痛、五十肩，或是失眠、焦慮的困擾，都可以跟我聊聊，讓我來協助您哦。"
