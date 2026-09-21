import sounddevice as sd

print("\n" + "="*20 + " 🎤 體檢本機所有音訊裝置清單 🔊 " + "="*20)
devices = sd.query_devices()
default_output = sd.query_devices(kind='output')

for idx, dev in enumerate(devices):
    # 只要是大於 0 的，代表是播放裝置 (喇叭/耳機)
    if dev['max_output_channels'] > 0:
        is_default = "🌟 [目前系統預設]" if dev['name'] == default_output['name'] else ""
        print(f" 🎯 裝置 ID [{idx}]: {dev['name']} | 支援最大聲道: {dev['max_output_channels']} {is_default}")

print("="*60)
print("\n💡 【除錯提示】：請看上方清單，找出你『目前真正有插線、聽得到聲音的喇叭或耳機名稱』，並記下它的【裝置 ID】。")
