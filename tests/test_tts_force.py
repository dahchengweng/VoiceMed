import sys
import os
import time
import soundfile as sf
import sounddevice as sd
import numpy as np

# 導入設定單例
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.services.config_service import ConfigService

def test_force_play():
    print("\n" + "="*20 + " 🔊 啟動強制實體通道 int16 放音測試 " + "="*20)
    config = ConfigService()
    
    # 1. 讀取我們剛剛鎖定的硬體裝置 ID
    target_device = config.get("TTS.output_device_id", 3)
    print(f" 🎯 正在強行綁定 Windows 實體播放裝置 ID: [{target_device}]")
    
    # 2. 讀取先前已經下載成功的實體 wav 檔案
    wav_path = "test_tts_output.wav"
    if not os.path.exists(wav_path):
        print(f"⚠️ 找不到先前生成的 {wav_path}，請先確認後台有執行過 Edge-TTS！")
        return
        
    wav_data, sample_rate = sf.read(wav_path)
    
    # 3. 強制執行最安全的 int16 正規化轉型
    max_val = np.max(np.abs(wav_data))
    if max_val > 0:
        wav_data = wav_data / max_val
    wav_data = (wav_data * 32767).astype(np.int16)
    
    print(f" 🚀 音訊矩陣高相容 int16 轉型通過，開始向裝置 [{target_device}] 灌入波形訊號...")
    
    # 4. 強制對齊裝置播放
    try:
        sd.play(wav_data, sample_rate, device=target_device)
        sd.wait() # 阻塞等待播放完畢
        print(" 🎉 訊號播放完畢！")
    except Exception as e:
        print(f" ❌ 該裝置 ID [{target_device}] 無法被驅動開啟，原因: {e}")
        
    print("="*60 + "\n")

if __name__ == "__main__":
    test_force_play()
