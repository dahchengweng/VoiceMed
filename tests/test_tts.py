import sys
import os
import time

# 🎯【中文字路徑強效天險】：利用 __file__ 向上推算兩層，精準定位實體根目錄的絕對路徑
current_file_path = os.path.abspath(__file__) # 取得 test_tts.py 的絕對路徑
tests_dir = os.path.dirname(current_file_path) # 取得 tests 資料夾
project_root = os.path.abspath(os.path.join(tests_dir, "..")) # 取得專案根目錄

# 將絕對路徑強行推入 Python 搜尋鏈的最前端，徹底阻斷編碼干擾，認得 app 與 core
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.services.config_service import ConfigService
from app.services.log_service import LogService
from app.services.edge_tts_service import EdgeTTSService

def test_tts_voice_pipeline():
    print("\n" + "="*20 + " 🔊 開始測試 EdgeTTSService (台灣女聲曉臻) " + "="*20)
    
    # 1. 初始化基礎環境與日誌單例
    config = ConfigService()
    log = LogService()
    
    # 2. 驗證 Singleton 物件唯一性
    log.info("[TestTTS] 正在呼叫 EdgeTTSService 實例 1...")
    tts1 = EdgeTTSService()
    
    log.info("[TestTTS] 正在呼叫 EdgeTTSService 實例 2 (驗證單例唯一性)...")
    tts2 = EdgeTTSService()
    
    print(f"\n   📦 TTS 實例 1 記憶體位址: {id(tts1)}")
    print(f"   📦 TTS 實例 2 記憶體位址: {id(tts2)}")
    
    # 執行單例中斷天險斷言
    assert tts1 is tts2, "❌ 架構錯誤：EdgeTTSService 不是 Singleton 單例！"
    log.info("✅ Singleton 單例驗證成功！\n")
    
    # 3. 設計專屬於台灣身心復健診所前台的測試朗讀文本
    test_medical_text = (
        "您好！我是診所的前台衛教機器人。關於您提到今天腰部和背部蠻酸痛的狀況，"
        "請不用太擔心。這有可能是長時間姿勢不良引起的闊背肌緊繃，或是輕微的肌腱發炎。"
        "等一下護理師會幫您安排熱敷與物理治療，請先在候診區稍微休息一下哦。"
    )
    
    log.info(f"[TestTTS] 🎬 準備投遞文字至微軟雲端進行極速合成，文字內容：")
    print(f"   💬 「{test_medical_text}」\n")
    
    # 4. 執行真實語音合成與硬體放音測試
    start_time = time.time()
    
    # output_path 設定在根目錄下，開啟 audio_play=True 進行實時放音，to_write=True 保留 debug 檔案
    output_file = tts1.generate_response_audio(
        gen_text=test_medical_text,
        output_path="test_tts_output.wav",
        audio_play=True,
        to_write=True
    )
    
    duration = time.time() - start_time
    log.info(f"⚡ 雲端合成與派發總計耗時: {duration:.2f} 秒。")
    
    # 5. 輸出最終檢測報告
    print("\n" + "-"*20 + " 📊 語音放音硬體對齊報告 " + "-"*20)
    print(f" 📂 暫存緩衝音訊路徑: {os.path.abspath(output_file)}")
    print(f" 🎤 指定朗讀音色: {tts1.voice} (台灣腔女聲)")
    print(f" 🚏 檔案是否存在: {os.path.exists(output_file)}")
    print("-" * 62)
    
    # 斷言防線：確保實體音訊檔有被順利下載下來
    assert os.path.exists(output_file) and os.path.getsize(output_file) > 0, "❌ 雲端語音下載失敗或檔案毀損！"
    
    log.info("[TestTTS] ⏳ 背景非同步放音執行中，請聆聽喇叭或耳機是否有親切聲音...")
    print("👉 【提示】：由於播放是非阻塞的，程式將在 10 秒後自動結束。")
    time.sleep(10.0) # 預留 10 秒讓曉臻把長衛教文優雅地唸完
    
    log.info("🎉 [TestTTS] EdgeTTSService 獨立語音放音功能全數測試通過！")
    print("="*75 + "\n")

if __name__ == "__main__":
    try:
        test_tts_voice_pipeline()
    except KeyboardInterrupt:
        print("\n👋 測試已被使用者手動取消。")
