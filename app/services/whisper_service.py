import threading
from faster_whisper import WhisperModel
from app.services.log_service import LogService
import torch
import time
from app.services.config_service import ConfigService

class WhisperService:
    _instance = None
    _lock = threading.Lock()  # 確保執行緒安全 (Thread-Safe)

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(WhisperService, cls).__new__(cls)
                cls._instance._initialized = False
                config = ConfigService()
                cls._instance.logger = LogService()
                model_path = config.get('ASR.model_path',"")
                
                cls._instance.model = WhisperModel(
                        model_size_or_path=model_path,
                        device="cuda" if torch.cuda.is_available() else "cpu",
                        compute_type="int8_float16" if torch.cuda.is_available() else "int8"
                    )
                cls._instance.initial_prompt = "這是台灣本土的身心科與復健科語音諮詢。請精準將語音轉化為繁體中文，並使用在地醫學常用詞彙，如五十肩、憂鬱症、顳顎關節障礙、物理治療。"
                cls._instance.logger.info("✨ [ASR] 成功！本地巨型模型已完美載入，快車道待命！")
            return cls._instance

    
    def transcribe(self, audio_path: str,init_prompt:str=None) -> str:
        """語音轉文字（繁體中文最佳化）"""
        
        segments, info = self.model.transcribe(
            audio_path,
            language="zh",
            task="transcribe",
            beam_size=5,
            initial_prompt=self.initial_prompt if init_prompt is None else init_prompt ,
            temperature=[0.0,0.2,0.4],
            condition_on_previous_text=False,
            no_speech_threshold=0.6,
            compression_ratio_threshold=1.2
        )
        return "".join([segment.text for segment in segments])

