import sys
import os
import time
import threading

# 🎯 強制將專案根目錄加入 Python 搜尋路徑，確保跨資料夾 import 絕對對齊
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.config_service import ConfigService
from app.services.log_service import LogService
from app.services.whisper_service import WhisperService
from app.core.audio_hardware_engine import AudioHardwareEngine

# 全域事件，用來在背景錄音完成後通知主執行緒
recording_complete_event = threading.Event()
saved_wav_path = "customer_voice.wav"

def on_record_complete_callback(wav_path):
    """ 當底層硬體引擎 VAD 錄音結束或靜音斷句觸發時 """
    global saved_wav_path
    saved_wav_path = wav_path
    # 解鎖主執行緒的等待狀態
    recording_complete_event.set()

def test_live_recording_and_speech_brain():
    print("\n" + "="*20 + " 🎙️ 本地端即時錄音與 ASR 大腦功能測試 " + "="*20)
    
    # 1. 初始化全域日誌與基礎環境單例
    config = ConfigService()
    log = LogService()
    
    # 2. 初次加載本地巨型 faster-whisper-medium 模型 (此步因模型大需耗時數秒)
    log.info("[TestSpeech] 正在初次加載本地實體路徑之 medium 模型至硬體...")
    start_load_time = time.time()
    whisper_service = WhisperService()
    log.info(f"✅ 語音大腦載入完畢！總耗時: {time.time() - start_load_time:.2f} 秒。")
    
    # 3. 初始化並開工全雙工音訊硬體引擎
    log.info("[TestSpeech] 正在啟動底層 AEC 全雙工雙軌硬體引擎...")
    hardware_engine = AudioHardwareEngine()
    
    # 調整 VAD 參數天險：將靜音判定秒數拉長，確保在 5 秒測試期內不會被過早斷句
    hardware_engine.silence_duration = 1.2 
    
    # 綁定錄音完成事件至我們的 callback
    hardware_engine.on_complete_callback = on_record_complete_callback
    hardware_engine.start_engine()
    log.info("✅ 麥克風音訊通道已就緒。")
    
    # 4. 前台操作引導防線
    print("\n" + "-"*60)
    print("📢 【操作步驟】：")
    print("   1. 請在鍵盤按下 [ Enter ] 鍵，系統會立刻啟動錄音。")
    print("   2. 對著麥克風說話（如：『護理師你好，我最近睡得很不好，肩膀也常常很緊繃。』）")
    print("   3. 請連續說話，系統在 5 秒後會自動強制作收錄音並執行大腦檢測。")
    print("-"*60)
    
    input("\n👉 請按下 [ Enter ] 鍵開始錄音...")
    
    print("\n🔴 [🔴 錄音啟動] 請開始對著麥克風說話...")
    log.info("[TestSpeech] 正在將 VAD 狀態機強制切換為 RECORDING 軌道...")
    
    # 強制啟動底層狀態機進入錄音區塊
    hardware_engine.vad_state = "RECORDING"
    hardware_engine.recorded_chunks = []
    
    # 讓背景持續錄製精準的 5 秒鐘
    time.sleep(5.0)
    
    print("\n\n⏹️ [⏹️ 錄音結束] 5秒時間到！正在進行音訊清洗與實體存檔...")
    
    # 呼叫底層引擎將這 5 秒的記憶體音訊塊打包寫入磁碟 (customer_voice.wav)
    hardware_engine._wrap_up_recording()
    
    # 5. 安全等待背景執行緒將實體檔案寫入完畢
    log.info("[TestSpeech] 正在等待音訊檔案安全鎖解鎖...")
    recording_complete_event.wait(timeout=3)
    
    # 6. 安全關閉硬體引擎串流，避免佔用裝置
    hardware_engine.stop_engine()
    
    if not os.path.exists(saved_wav_path) or os.path.getsize(saved_wav_path) == 0:
        log.error("❌ 錄音失敗！未能在根目錄成功捕捉到實體音訊檔案。")
        return
        
    # 7. 將剛剛錄製的燙手音訊檔丟進本地 medium 大腦進行完全離線推論
    log.info(f"[TestSpeech] 🎬 實體音訊鎖已取得！開始發送至本地大模型進行繁體中文轉錄...")
    
    start_transcribe_time = time.time()
    transcribed_text = whisper_service.transcribe(saved_wav_path)
    transcribe_duration = time.time() - start_transcribe_time
    
    # 8. 輸出最終轉錄檢測報告
    print("\n" + "="*20 + " 📊 即時語音大腦測試最終報告 " + "="*20)
    print(f" 📂 錄製音訊路徑: {os.path.abspath(saved_wav_path)}")
    print(f" ⏱️ 語音推論耗時: {transcribe_duration:.2f} 秒")
    print(f" 🇹🇼 護理語境繁體文字: 「{transcribed_text}」")
    print("="*67)
    
    if len(transcribed_text.strip()) > 0:
        log.info("🎉 [TestSpeech] 本地巨型語音大腦即時對話測試百分之百完美成功！")
    else:
        log.warning("⚠️ [TestSpeech] 轉錄文字為空。請確認麥克風是否開啟，或是錄音時是否有發出聲音？")
    print("\n")

if __name__ == "__main__":
    try:
        test_live_recording_and_speech_brain()
    except KeyboardInterrupt:
        print("\n👋 測試已被使用者手動取消。")
