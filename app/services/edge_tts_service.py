import os
import sys
import threading
import asyncio
import numpy as np  # 🎯 核心防線：導入 numpy 負責矩陣 int16 轉型與音量正規化
import soundfile as sf
import sounddevice as sd
import edge_tts

# 🎯【核心路徑安全天險】：利用 __file__ 向上推算三層，強迫系統 100% 認得 core 資料夾
current_file_path = os.path.abspath(__file__)
services_dir = os.path.dirname(current_file_path)
app_dir = os.path.dirname(services_dir)
project_root = os.path.dirname(app_dir)

if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.core.audio_hardware_engine import AudioHardwareEngine
from app.services.config_service import ConfigService
from app.services.log_service import LogService

class EdgeTTSService:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(EdgeTTSService, cls).__new__(cls)
                    config = ConfigService()
                    cls._instance.log = LogService()
                    
                    # 讀取微軟音色與速率
                    cls._instance.voice = config.get("TTS.voice", "zh-TW-HsiaoChenNeural")
                    cls._instance.speech_rate = config.get("TTS.rate", "+5%")
                    
                    # 🎯【硬體定位天險】：從 config.json 讀取我們剛測試成功的實體喇叭 ID 3
                    cls._instance.output_device_id = config.get("TTS.output_device_id", 3)
                    cls._instance.infer_lock = threading.Lock()
                    
                    cls._instance.log.info(f"[EdgeTTSService] 🔊 台灣女聲曉臻放音單例完全體部署。強制綁定實體喇叭 ID: {cls._instance.output_device_id}")
        return cls._instance

    def generate_response_audio(self, gen_text: str, output_path: str = "temp_output.wav", audio_play: bool = True, to_write: bool = False) -> str:
        """ 純文字直通微軟雲端，並使用 int16 相容轉型防線進行非同步音訊播放 """
        with self.infer_lock:
            text_copy = str(gen_text).strip()
            if not text_copy:
                return output_path

            # 文本強效清洗，移除所有前綴雜訊，完全對齊台灣護理語境
            clean_speech = text_copy.replace("「", "").replace("」", "").replace("“", "").replace("”", "")
            clean_speech = clean_speech.replace("助理覆誦台詞：", "").replace("助理覆誦台詞", "")
            clean_speech = clean_speech.replace("店員覆誦台詞：", "").replace("店員覆誦台詞", "")
            clean_speech = clean_speech.replace("機器人覆誦：", "").replace("機器人回應：", "")
            clean_speech = clean_speech.replace("護理師說：", "").replace("護士說：", "").strip()

            async def _run_async_tts():
                communicate = edge_tts.Communicate(text=clean_speech, voice=self.voice, rate=self.speech_rate)
                await communicate.save(output_path)

            try:
                # 執行非同步雲端下載
                asyncio.run(_run_async_tts())
                
                if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
                    self.log.error("[EdgeTTSService] ❌ 微軟雲端語音合成檔案失敗，檔案大小為 0。")
                    return output_path
                
                # 讀回原始音訊數據（微軟 edge-tts 原生採樣率固定為 24000Hz）
                wav_data, sample_rate = sf.read(output_path)
                
                # 🎯【Windows 核心音效卡相容防線】：將 float32 數據強制安全正規化並轉為 int16
                if wav_data.dtype != np.int16:
                    max_val = np.max(np.abs(wav_data))
                    if max_val > 0:
                        wav_data = wav_data / max_val
                    # 放大並轉為標准 16bit 整數波形，徹底解決 Windows 假性靜音問題
                    wav_data = (wav_data * 32767).astype(np.int16)
                
                if audio_play:
                    self.log.info(f"[EdgeTTSService] 🔊 正在發送相容性 int16 語音數據至實體硬體...")
                    
                    # 優先調用全雙工核心硬體引擎進行非阻塞投放
                    try:
                        AudioHardwareEngine().play_wav_async(wav_data, src_fps=sample_rate)
                    except Exception as hardware_err:
                        self.log.warning(f"[EdgeTTSService] ⚠️ 全雙工核心播放阻斷: {hardware_err}，自動切換【原生安全通道 B】...")
                        
                        # 🎯【原生安全通道 B】：使用指定實體硬體 ID 進行非阻塞播放
                        def _fallback_play():
                            try:
                                sd.play(wav_data, sample_rate, device=self.output_device_id)
                                sd.wait()
                            except Exception as sd_err:
                                LogService().error(f"[EdgeTTSService] 🚨 原生相容放音管道也全面崩潰: {sd_err}")
                        
                        threading.Thread(target=_fallback_play, daemon=True).start()

                if to_write:
                    sf.write(output_path, wav_data, sample_rate)
            
                return output_path
                
            except Exception as e:
                self.log.error(f"[EdgeTTSService] ❌ 語音合成或硬體對齊失敗: {str(e)}")
                return output_path
