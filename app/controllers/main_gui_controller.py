import threading
from PyQt6.QtCore import QObject, pyqtSignal, QTimer
from app.services.config_service import ConfigService
from app.services.log_service import LogService
from app.services.vector_service import VectorService
from core.audio_hardware_engine import AudioHardwareEngine
from app.controllers.gui_brain_worker import GUIBrainWorker

class MainGUIController(QObject):
    """
    🧠 GUI 核心商務邏輯控制器 (Controller)。
    完全接管 View 的所有按鈕與硬體動作，並透過 Signals 將結果安全更新回 UI。
    """
    # 定義送回給 View 的通知信號
    signal_append_log = pyqtSignal(str)
    signal_update_chat = pyqtSignal(str, str) # (role, content)
    signal_update_vad_ui = pyqtSignal(str, int) # (state, progress_value)
    signal_import_finished = pyqtSignal(bool, str) # (success, message)

    def __init__(self):
        super().__init__()
        self.config = ConfigService()
        self.log = LogService()
        self.hardware_engine = AudioHardwareEngine()
        self.vector_service = VectorService()
        
        self.brain_thread = None
        self.is_brain_processing = False

        # 初始化背景定時狀態監視器 (每 30 毫秒抓一次硬體 VAD 與 RMS)
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self._poll_hardware_status)

    def toggle_voice_engine(self, should_start: bool):
        """ 掌控全雙工硬體引擎開關與掛鉤註冊 """
        if should_start:
            # 綁定底層硬體回呼至 Controller 的內部處理方法
            self.hardware_engine.on_record_start = self._on_mic_start
            self.hardware_engine.on_complete_callback = self._on_mic_complete
            self.hardware_engine.register_barge_in_callback(self._on_barge_in)
            
            self.hardware_engine.start_engine()
            self.status_timer.start(30)
            self.signal_append_log.emit("🎙️ 全雙工硬體串流已成功啟動！麥克風進入持續聽取狀態...")
        else:
            self.hardware_engine.stop_engine()
            self.status_timer.stop()
            self.signal_append_log.emit("🔇 全雙工硬體串流已安全關閉。")

    def sync_vad_settings(self, rms_floor: float, silence_limit: float):
        """ 動態將 View 調整的靈敏度參數同步注入底層 """
        self.hardware_engine.noise_floor = rms_floor
        self.hardware_engine.silence_duration = silence_limit

    def execute_vector_import(self):
        """ 大批量向量庫匯入邏輯 (採用獨立 Thread 防卡死) """
        def _async_import():
            try:
                self.vector_service.import_datasets_from_config()
                self.signal_import_finished.emit(True, "🎉 向量庫同步持久化保存完畢！")
            except Exception as e:
                self.signal_import_finished.emit(False, f"❌ 向量庫匯入失敗: {str(e)}")
        
        threading.Thread(target=_async_import, daemon=True).start()

    # ─── 內部私有處理方法 (時序與執行緒天險) ───
    def _poll_hardware_status(self):
        """ 定時輪詢硬體 VAD 與平滑 RMS 能量值，轉化為 UI 信號送回 """
        state = self.hardware_engine.vad_state
        progress_value = 0
        
        if self.hardware_engine.rms_history:
            smooth_rms = sum(self.hardware_engine.rms_history) / len(self.hardware_engine.rms_history)
            progress_value = int(min(max(smooth_rms * 250, 0), 100))
            
        self.signal_update_vad_ui.emit(state, progress_value)

    def _on_mic_start(self):
        """ 背景 VAD 判定跨過開口門檻 """
        self.signal_append_log.emit("⚡ [VAD 通知] 偵測到病患發聲，系統已自動開啟音訊快取錄製...")

    def _on_mic_complete(self, wav_path):
        """ 背景錄音完畢，自動解耦派發異步大腦工作執行緒 """
        if self.is_brain_processing:
            self.signal_append_log.emit("⚠️ 提示：異步大腦正在運算前一題，已自動拋棄此次重疊雜訊。")
            return
            
        self.is_brain_processing = True
        
        # 初始化異步 Worker Thread
        self.brain_thread = GUIBrainWorker(wav_path)
        
        # 串接 Worker 的信號至 Controller 轉發
        self.brain_thread.signal_status_update.connect(self.signal_append_log.emit)
        self.brain_thread.signal_chat_update.connect(self.signal_update_chat.emit)
        self.brain_thread.signal_brain_finished.connect(self._on_brain_worker_done)
        
        # 異步開工
        self.brain_thread.start()

    def _on_brain_worker_done(self):
        self.is_brain_processing = False

    def _on_barge_in(self):
        """ 🎯【插嘴即停天險】若病患發聲，立刻作廢當前大腦，並派發 UI 信號 """
        if self.is_brain_processing and self.brain_thread:
            self.is_brain_processing = False
            
        self.signal_append_log.emit("⚡ [AEC 攔截天險] 偵測到病患強行插嘴！已擊落機器人語音播放佇列，就地重置大腦！")
