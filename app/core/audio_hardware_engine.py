# core/audio_hardware_engine.py
import threading
import queue
import numpy as np
import sounddevice as sd
from app.services.log_service import LogService
from app.core.vad_state_machine import VADStateMachine  # 🎯 導入拆包後的純邏輯狀態機

class AudioHardwareEngine:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(AudioHardwareEngine, cls).__new__(cls)
                cls._instance.logger = LogService()
                cls._instance.sample_rate = kwargs.get("sample_rate", 16000)
                cls._instance.block_size = kwargs.get("block_size", 1024)
                cls._instance.channels = 1
                
                # 狀態與硬體控制
                cls._instance.is_running = False
                cls._instance.stream = None
                
                # 🎯 實例化並持有拆包後的純邏輯狀態機，達成極致解耦
                cls._instance.vad_brain = VADStateMachine(cls._instance.sample_rate, cls._instance.block_size)
                
                # 執行緒安全非同步播放佇列
                cls._instance.playback_queue = queue.Queue()
                cls._instance.current_play_chunk = None
                
                # 全雙工硬體執行緒安全鎖，阻斷時序干擾
                cls._instance.io_lock = threading.Lock()
                
                # 將狀態機內部的插嘴事件與硬體內部的清空佇列進行物理對齊
                cls._instance.vad_brain.on_barge_in_trigger = cls._instance.clear_playback_queue
                
                cls._instance.logger.info("[HardwareEngine] 🚀 純硬體串流驅動管道單例初始化成功。")               
                
            return cls._instance

    @property
    def vad_state(self):
        """ 向上暴露給 View 元件讀取的自適應屬性 """
        return self.vad_brain.vad_state

    @property
    def rms_history(self):
        return self.vad_brain.rms_history

    setattr = lambda self, name, value: setattr(self.vad_brain, name, value) if hasattr(self.vad_brain, name) else super().__setattr__(name, value)

    def register_barge_in_callback(self, callback_func):
        """ 註冊外掛對話狀態機要使用的插嘴掛鉤 """
        self.vad_brain.register_barge_in_callback(callback_func)

    def clear_playback_queue(self):
        """ 🎯【插嘴即停天險】核心硬體佇列就地排空 """
        with self.io_lock:
            if self.playback_queue.empty() and self.current_play_chunk is None:
                return
            with self.playback_queue.mutex:
                self.playback_queue.queue.clear()
            self.current_play_chunk = None
            self.logger.info("An 🔇 [HardwareEngine] AEC插嘴通訊天險觸發：播放佇列已瞬間完全就地清除！")

    def play_wav_async(self, wav_data: np.ndarray, src_fps: int = 24000):
        """ 非阻塞非同步播音接口：內建執行緒安全鎖，並在重採樣前重置 VAD 狀態 """
        with self.io_lock:
            # 播音的瞬間，強迫純邏輯狀態機重置，防止回滲
            self.vad_brain.reset_state()
            
            # 執行重採樣 (降頻至 16000Hz)
            if src_fps != self.sample_rate:
                duration = len(wav_data) / src_fps
                num_samples = int(duration * self.sample_rate)
                wav_16k = np.interp(
                    np.linspace(0, len(wav_data), num_samples, endpoint=False),
                    np.arange(len(wav_data)),
                    wav_data
                ).astype(np.float32)
            else:
                wav_16k = wav_data.astype(np.float32)
                
            if len(wav_16k.shape) > 1:
                wav_16k = np.mean(wav_16k, axis=1)

            total_samples = len(wav_16k)
            chunk_count = 0
            for i in range(0, total_samples, self.block_size):
                chunk = wav_16k[i : i + self.block_size]
                if len(chunk) < self.block_size:
                    pad_length = self.block_size - len(chunk)
                    chunk = np.concatenate([chunk, np.zeros(pad_length, dtype=np.float32)])
                self.playback_queue.put(chunk.reshape(-1, 1))
                chunk_count += 1
            self.logger.info(f"🎵 [HardwareEngine] 護理衛教音訊切塊投放完畢，共計 {chunk_count} 塊。")

    def _wire_callback(self, indata, outdata, frames, time_info, status):
        """ 🔥 純粹的全雙工硬體中斷回呼：只做 I/O 交換，不包含任何複雜業務邏輯 """
        if not self.io_lock.acquire(blocking=False):
            outdata.fill(0)
            return
            
        try:
            is_speaker_playing = False
            
            # 1. 喇叭出音軌道 + 0.35 動態壓制
            if self.current_play_chunk is None and not self.playback_queue.empty():
                self.current_play_chunk = self.playback_queue.get_nowait()
                
            if self.current_play_chunk is not None:
                ducked_chunk = self.current_play_chunk * 0.35
                outdata[:] = ducked_chunk
                self.current_play_chunk = None
                is_speaker_playing = True
            else:
                outdata.fill(0)
                if not self.playback_queue.empty():
                    is_speaker_playing = True

            # 2. 麥克風輸入軌道 + 2.5 軟體增益
            mic_gain_factor = 2.5
            aec_clean = indata.copy() * mic_gain_factor

            # 3. 換手！將數據交由「純邏輯狀態機」進行能量計算與狀態流轉
            self.vad_brain.process_audio_chunk(aec_clean, is_speaker_playing)
            
        finally:
            self.io_lock.release()

    def start_engine(self):
        if self.is_running:
            return
        self.is_running = True
        try:
            self.stream = sd.Stream(
                samplerate=self.sample_rate,
                blocksize=self.block_size,
                channels=self.channels,
                device=(sd.default.device, sd.default.device), 
                callback=self._wire_callback
            )
            self.stream.start()
            self.logger.info(f"🎙️🎛️ [HardwareEngine] 雙工純驅動硬體管道已安全啟動！")
        except Exception as e:
            self.logger.info(f"⚠️ 預設對齊失敗，嘗試相容直啟模式... 原因: {e}")
            self.stream = sd.Stream(
                samplerate=self.sample_rate,
                blocksize=self.block_size,
                channels=self.channels,
                callback=self._wire_callback
            )
            self.stream.start()

    def stop_engine(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()
        self.is_running = False
