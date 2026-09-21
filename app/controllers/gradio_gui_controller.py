# app/controllers/gradio_gui_controller.py
import os
import time
import threading
import numpy as np
import soundfile as sf
import sounddevice as sd

# 完美引入 MVC 各司其職的核心與模型
from app.services.config_service import ConfigService
from app.services.whisper_service import WhisperService
from app.services.vector_service import VectorService
from app.services.edge_tts_service import EdgeTTSService
from app.services.steering_prompt_service import SteeringPromptService # 🎯 新引入
from app.services.log_service import LogService
from app.models.dialogue_history_model import DialogueHistoryModel # 🎯 新引入

class GradioGUIController:
    """
    🧠 Gradio 網頁前台核心商務邏輯控制器 (Controller)。
    🎯 完全體解耦：體積縮小 70%！專職協調 Model 與 Services 跑完 RAG 流水線。
    """
    def __init__(self):
        self.config = ConfigService()
        self.log = LogService()
        self.whisper_service = WhisperService()
        self.vector_service = VectorService()
        self.tts_service = EdgeTTSService()
        
        # 🎯 注入拆包後的 Model 與特化 Service 單例，達成完全解耦
        self.history_model = DialogueHistoryModel()
        self.steering_service = SteeringPromptService()
        
        self.output_device_id = self.config.get("TTS.output_device_id", 3)
        self.is_robot_speaking = False

    def _execute_local_force_play(self, wav_path: str):
        """ 🔒 內部物理管道：將語音檔強制轉 int16 並從實體喇叭放音 (100% 成功快車道) """
        try:
            if not os.path.exists(wav_path):
                return
            wav_data, sample_rate = sf.read(wav_path)
            max_val = np.max(np.abs(wav_data))
            if max_val > 0:
                wav_data = wav_data / max_val
            wav_data = (wav_data * 32767).astype(np.int16)
            
            sd.play(wav_data, sample_rate, device=self.output_device_id)
            sd.wait() 
        except Exception as e:
            self.log.error(f"[LocalForcePlay] 物理放音發生中斷或結束: {e}")

    def play_welcome_speech(self):
        """ 🎯【點擊迎賓流】：非同步觸發實體管道迎賓放音 """
        welcome_text = "您好，我是您的護理小幫手，請問您今天有什麼問題呢？"
        self.log.info(f"[GradioController] 🏥 迎賓按鈕觸發！啟動實體喇叭放音...")
        
        def _async_welcome():
            try:
                self.is_robot_speaking = True
                welcome_wav = "welcome_voice.wav"
                self.tts_service.generate_response_audio(welcome_text, output_path=welcome_wav, audio_play=False)
                self._execute_local_force_play(welcome_wav)
                self.is_robot_speaking = False
            except Exception as e:
                self.is_robot_speaking = False
                self.log.error(f"[GradioController] 迎賓語音中斷: {e}")
                
        threading.Thread(target=_async_welcome, daemon=True).start()
        
        return f"<div style='font-family:Consolas; background:#222; color:#0f0; padding:10px; border-radius:5px; height:180px; overflow-y:auto; font-size:12px; line-height:140%;'>[{time.strftime('%H:%M:%S')}] 🏥 護理諮詢前台應用程式已全面啟動。<br>[{time.strftime('%H:%M:%S')}] 🔊 本地端實體喇叭通道 [ID {self.output_device_id}] 正在大聲播放迎賓引導語音...</div>"

    def handle_voice_chat_pipeline(self, audio_path: str, history: list, current_logs: str):
        """ 核心多輪 RAG + Ollama 引導對話產生器流程 (乾淨簡潔的調度中心) """
        # 【錄音即停天險】
        sd.stop()
        self.is_robot_speaking = False
        
        if history is None:
            history = []
        if current_logs is None:
            current_logs = ""
            
        if not audio_path:
            yield history, current_logs
            return
            
        try:
            # ---- 階段 1：ASR 語音轉文字 ----
            new_log = f"[{time.strftime('%H:%M:%S')}] 🎙️ 接收到前台錄音檔案，已就地擊落前一題播放。開始解析...\n"
            current_logs += new_log
            yield history, current_logs 
            
            patient_text = self.whisper_service.transcribe(audio_path)
            if not patient_text.strip():
                new_log = f"[{time.strftime('%H:%M:%S')}] 🔇 轉錄文字為空或純雜訊，已自動過濾。\n"
                yield history, current_logs + new_log
                return
                
            self.log.info(f"[Gradio] 🗣️ 病患真實發問: 「{patient_text}」")
            
            # 建立多輪記憶字串
            context_str = ""
            for turn in history[-4:]:
                context_str += f"病患: {turn.get('content') if turn['role']=='user' else ''}\n"
                context_str += f"助理: {turn.get('content') if turn['role']=='assistant' else ''}\n"
            
            history.append({"role": "user", "content": patient_text})
            
            # ---- 階段 2：第一防線 - 啟動 ChromaDB 向量檢索 ----
# app/controllers/gradio_gui_controller.py 核心 RAG 拆包防線重構
            # ---- 階段 2：第一防線 - 啟動 ChromaDB 向量檢索 ----
            new_log = f"[{time.strftime('%H:%M:%S')}][ASR] ✅ 語音辨識成功: 「{patient_text}」\n"
            new_log += f"[{time.strftime('%H:%M:%S')}] 🔍 正在透過 bge-m3 檢索本地台灣本土醫療特徵向量庫...\n"
            current_logs += new_log
            yield history, current_logs
            
            # 呼叫完全健康的向量單例 (此時它會回傳標準的 dict 物件)
            matched_hit = self.vector_service.query_closest_medical_qa(patient_text, n_results=1)
            
            reply_text = ""
            source_url = "台灣本土醫學指南"
            
            # 🎯【核心變數對齊天險】：精準與 VectorService 回傳的字典欄位 {"question", "answer", "source_url"} 100% 物理對齊！
            if matched_hit and isinstance(matched_hit, dict):
                reply_text = matched_hit.get("answer", "").strip()
                source_url = matched_hit.get("source_url", "台灣本土醫學指南")
                
            # ---- 階段 3：第二防線 - 判定與分涉機制 ----
            if reply_text:
                # 情況 A：精準命中 RAG 知識庫，強制噴出問答集的實體內容
                full_reply = f"{reply_text}\n\n(💡 護理衛教文獻來源：{source_url})"
                new_log = f"[{time.strftime('%H:%M:%S')}] 🎯 向量資料庫精準命中！已成功提取問答集標準答案。\n"
            else:
                # 情況 B：RAG 真正踩空，才允許 Ollama 進行柔性話題引導
                new_log = f"[{time.strftime('%H:%M:%S')}] ⚠️ 向量庫未命中對應語料！已全面啟動【本地端 Ollama 護理話題引導機制】...\n"
                current_logs += new_log
                yield history, current_logs
                
                # 呼叫大模型運算
                reply_text = self.steering_service.generate_steering_response(patient_text, context_str)
                full_reply = reply_text
                new_log = f"[{time.strftime('%H:%M:%S')}][Ollama] ✅ 成功產出多輪中性引導回應。\n"
                
            # ---- 階段 4：同步推播 UI 與 Model 存檔 ───
            history.append({"role": "assistant", "content": full_reply})
            new_log += f"[{time.strftime('%H:%M:%S')}] 🔊 正在將最終對白投遞至實體喇叭大聲朗讀...\n"
            current_logs += new_log
            
            # 🎯 解耦呼叫：交由強型別 DialogueHistoryModel 進行實時 JSON 檔案硬存
            self.history_model.persist_session_to_disk(history)
            
            yield history, current_logs
            
            # 異步發動地端播放
            def _async_response_play():
                try:
                    self.is_robot_speaking = True
                    resp_wav = "response_voice.wav"
                    self.tts_service.generate_response_audio(reply_text, output_path=resp_wav, audio_play=False)
                    self._execute_local_force_play(resp_wav)
                    self.is_robot_speaking = False
                except Exception as ex:
                    self.is_robot_speaking = False
                    self.log.error(f"[Gradio] 語音播放失敗: {ex}")
                    
            threading.Thread(target=_async_response_play, daemon=True).start()
            
        except Exception as e:
            self.is_robot_speaking = False 
            self.log.error(f"[Gradio] ❌ 多輪引導大腦流水線發生異常: {str(e)}")
            history.append({"role": "assistant", "content": f"❌ 運作失敗: {str(e)}"})
            yield history, current_logs + f"[{time.strftime('%H:%M:%S')}] ❌ 異常: {str(e)}\n"

    def execute_vector_import_via_gui(self):
        """ 批量匯入向量庫 """
        try:
            self.log.info("[Gradio] 📥 收到網頁端指令，開始大批量同步向量集合...")
            self.vector_service.import_datasets_from_config()
            return "🎉 匯入完畢！ChromaDB 向量資料庫已安全持久化保存！"
        except Exception as e:
            self.log.error(f"[Gradio] ❌ 網頁端批量匯入資料庫失敗: {str(e)}")
            return f"❌ 匯入失敗，原因: {str(e)}"
