# core/vad_state_machine.py
import os
import sys
import time
import threading
import numpy as np
import soundfile as sf
from app.services.log_service import LogService

class VADStateMachine:
    """
    🎚️ 醫療級語音活動偵測 (VAD) 純邏輯狀態機。
    完全抽離作業系統硬體驅動，專職負責波形 RMS 能量計算、動態噪底追蹤、斷句判定與檔案持久化保存。
    """
    def __init__(self, sample_rate=16000, block_size=1024):
        self.logger = LogService()
        self.sample_rate = sample_rate
        self.block_size = block_size
        
        # 狀態機軌道控制
        self.vad_state = "IDLE"  # "IDLE", "RECORDING", "SILENT_WAIT"
        
        # 錄音記憶體快取暫存區
        self.recorded_chunks = []
        self.pre_roll_chunks = []
        self.pre_roll_limit = 15  # 約 0.5 秒前滾動防吞字緩衝
        
        # 智慧 VAD 動態參數
        self.noise_floor = 0.01
        self.threshold_rms = 0.03
        self.silence_duration = 0.4
        self.last_speech_time = 0.0
        self.rms_history = []
        
        # 🎯 動態目標檔名鎖，防範問卷多步驟腳本覆蓋
        self.output_filename = "patient_voice.wav"
        
        # 異步回呼掛鉤 (由 Controller 或外部 View 注入)
        self.on_record_start = None
        self.on_complete_callback = None
        self.on_barge_in_trigger = None

    def reset_state(self):
        """ 當大腦啟動或放音時，強制就地重置狀態機 """
        self.vad_state = "IDLE"
        self.recorded_chunks = []
        self.pre_roll_chunks = []
        self.rms_history = []

    def process_audio_chunk(self, aec_clean: np.ndarray, is_speaker_playing: bool):
        """ 🎯【核心解耦運作核心】：接收一幀音訊塊，執行智慧 VAD 狀態流轉與插嘴判定 """
        current_time = time.time()
        
        # 1. 計算當前幀的實時 RMS 能量與平滑化
        rms = np.sqrt(np.mean(aec_clean**2))
        self.rms_history.append(rms)
        if len(self.rms_history) > (2 if self.vad_state == "IDLE" else 12):
            self.rms_history.pop(0)
        smooth_rms = sum(self.rms_history) / len(self.rms_history)

        # 2. 狀態機核心分涉軌道
        if self.vad_state == "IDLE":
            self.pre_roll_chunks.append(aec_clean)
            if len(self.pre_roll_chunks) > self.pre_roll_limit:
                self.pre_roll_chunks.pop(0)
                
            # 動態追蹤環境白噪音 (Noise Floor)
            if smooth_rms < self.noise_floor * 1.5:
                self.noise_floor = (self.noise_floor * 0.98) + (smooth_rms * 0.02)
            
            # 🎯 智慧雙軌門檻天險：若機器人正在講話，強制將開口門檻拉高到 0.045 防止回音誤觸錄音
            if is_speaker_playing:
                self.threshold_rms = 0.045  
            else:
                self.threshold_rms = min(max(self.noise_floor + 0.004, 0.006), 0.016)
            
            # 💥 判定病患開口說話
            if smooth_rms > self.threshold_rms:
                self.vad_state = "RECORDING"
                self.recorded_chunks = list(self.pre_roll_chunks)
                self.pre_roll_chunks = []
                self.recorded_chunks.append(aec_clean)
                self.last_speech_time = current_time
                self.rms_history = []
                
                # 🎯【插嘴即停天險】若放音中偵測到開口，異步觸發插嘴擊落回呼
                if is_speaker_playing and self.on_barge_in_trigger:
                    self.on_barge_in_trigger()
                
                # 觸發錄音啟動外部事件
                if self.on_record_start:
                    threading.Thread(target=self.on_record_start, daemon=True).start()
                    
        elif self.vad_state == "RECORDING":
            self.recorded_chunks.append(aec_clean)
            if smooth_rms > self.threshold_rms:
                self.last_speech_time = current_time
            elif current_time - self.last_speech_time > self.silence_duration:
                self.last_speech_time = current_time
                self.vad_state = "SILENT_WAIT"
                
        elif self.vad_state == "SILENT_WAIT":
            if smooth_rms > self.threshold_rms:
                self.vad_state = "RECORDING"
                self.recorded_chunks.append(aec_clean)
                self.last_speech_time = current_time
            else:
                if current_time - self.last_speech_time > self.silence_duration:
                    self._wrap_up_recording_file()
                else:
                    self.recorded_chunks.append(aec_clean)

        # 3. 輸出終端機實時能量條
        self._draw_console_volume_bar(smooth_rms, self.threshold_rms)

    def _wrap_up_recording_file(self):
        """ 斷句判定成功，執行記憶體音訊塊打包存檔 """
        self.vad_state = "IDLE"
        self.rms_history = []
        if not self.recorded_chunks:
            return
            
        full_audio = np.concatenate(self.recorded_chunks, axis=0)
        self.recorded_chunks = []
        
        # 安全防線：過濾環境雜訊引發的無意義極短檔或無聲檔
        actual_audio_rms = np.sqrt(np.mean(full_audio**2))
        if actual_audio_rms < 0.006 or len(full_audio) < (self.sample_rate * 0.4):
            self.logger.info(f"\n🔇 [VAD天險] 攔截環境誤觸無聲檔 (RMS: {actual_audio_rms:.4f})，自動就地銷毀。")
            return
            
        filename = self.output_filename
        sf.write(filename, full_audio, self.sample_rate)
        self.logger.info(f"\n💾 [VAD機器] 成功錄製有效繁體語音檔 -> 『{filename}』 (RMS: {actual_audio_rms:.4f})。交付大腦解析...")
        
        # 異步觸發大腦轉錄
        if self.on_complete_callback:
            threading.Thread(target=self.on_complete_callback, args=(filename,), daemon=True).start()

    def _draw_console_volume_bar(self, rms_value: float, threshold: float):
        """ 繪製 0 延遲主控台動態波形能量條 """
        bar_length = 25
        filled_length = int(min(max(rms_value * 120, 0), bar_length))
        threshold_pos = int(min(max(threshold * 120, 0), bar_length))
        bar_chars = list("░" * bar_length)
        for i in range(filled_length):
            bar_chars[i] = "█"
        if 0 <= threshold_pos < bar_length:
            bar_chars[threshold_pos] = "|"
        bar_string = "".join(bar_chars)

        vad_display_map = {
            "IDLE": "🔵 護理聽取中",
            "RECORDING": "🔴 病患發聲中",
            "SILENT_WAIT": "🟡 靜音斷句中"
        }
        current_display_state = vad_display_map.get(self.vad_state, "🟢 系統待命")

        sys.stdout.write(
            f"\r狀態: [{current_display_state}] | 能量: [{bar_string}] (RMS: {rms_value:.3f} / 門檻: {threshold:.3f}) ]"
        )
        sys.stdout.flush()
