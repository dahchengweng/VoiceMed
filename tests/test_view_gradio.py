# tests/test_view_gradio.py
import os
import sys
import time
import asyncio
import edge_tts
import gradio as gr

# 🎯【中文字路徑強效天險】：利用 __file__ 向上推算兩層，精準定位實體根目錄的絕對路徑
current_file_path = os.path.abspath(__file__) # tests/test_view_gradio.py
tests_dir = os.path.dirname(current_file_path) # tests/
project_root = os.path.abspath(os.path.join(tests_dir, "..")) # 專案根目錄

if project_root not in sys.path:
    sys.path.insert(0, project_root)

# ─── 💡 核心隔離：本測試「絕對不引入」audio_hardware_engine 與任何 VAD 狀態機 ───
print("\n" + "="*20 + " 🔬 啟動 Gradio 原生網頁放音隔離測試器 " + "="*20)

def generate_pure_mp3():
    """ 純粹呼叫微軟雲端下載高相容性 mp3 迎賓檔 """
    welcome_text = "您好，我是您的護理小幫手，這是純粹的網頁原生解碼播放測試，請問您聽得到我的聲音嗎？"
    output_mp3 = "pure_test_welcome.mp3"
    
    print(f"⏳ [隔離測試] 正在調用微軟雲端合成音訊 -> {output_mp3}...")
    
    async def _download():
        communicate = edge_tts.Communicate(text=welcome_text, voice="zh-TW-HsiaoChenNeural", rate="+5%")
        await communicate.save(output_mp3)
        
    asyncio.run(_download())
    print("✅ [隔離測試] mp3 實體音訊檔已成功長出，大小:", os.path.getsize(output_mp3), "位元組。")
    
    # 建立漂亮的前端跑馬燈 HTML 日誌
    html_log = f"""
    <div style='font-family:Consolas; background:#111; color:#00ff00; padding:12px; border-radius:5px; height:180px; overflow-y:auto; font-size:13px; line-height:150%;'>
        [{time.strftime('%H:%M:%S')}] 🚀 隔離測試網頁加載成功！<br>
        [{time.strftime('%H:%M:%S')}] 📂 測試音訊目標: {os.path.abspath(output_mp3)}<br>
        [{time.strftime('%H:%M:%S')}] 🔊 瀏覽器正在發動原生 Web Audio API 解碼放音...
    </div>
    """
    return html_log, output_mp3

# ==============================================================================
# 🎨 建立不含任何硬體干擾的純粹 Gradio 6.0 畫布佈局
# ==============================================================================
with gr.Blocks(title="網頁音訊隔離除錯診斷器") as demo:
    
    gr.Markdown(
        """
        # 🎙️ Gradio 原生網頁放音相容性隔離測試面板
        本頁面專門用來測試 **Gradio 6.0 與 Google Chrome 瀏覽器** 是否具備原生播放聲音的能力。<br>
        **【診斷邏輯】**：本程式已完全割除 `AudioHardwareEngine` 背景錄音。若進入此網頁能順利聽到「*您好，我是您的護理小幫手...*」，即 100% 證明後台 RAG 流水線沒問題，兇手就是錄音硬體獨佔衝突！
        """
    )
    
    # 🎯 網頁原生播放器天險：隱藏常駐，配置為高相容性自動播放
    audio_player = gr.Audio(visible=False, autoplay=True)
    
    # 綠字 Log 看板
    log_panel = gr.HTML(
        value="<div style='font-family:Consolas; background:#222; color:#0f0; padding:10px; border-radius:5px; height:200px;'>⏳ 等待網頁加載中...</div>"
    )
    
    # 手動補播按鈕 (容錯防線：防止有些瀏覽器初次加載禁止自動放音，點擊此按鈕可強行播放)
    btn_retry = gr.Button("🔊 網頁沒聲音？點我手動觸發強行放音", variant="secondary")

    # ─── 網頁事件綁定 ───
    # A. 網頁一打開，全自動放音
    demo.load(
        fn=generate_pure_mp3,
        inputs=[],
        outputs=[log_panel, audio_player]
    )
    
    # B. 手動補播觸發
    btn_retry.click(
        fn=generate_pure_mp3,
        inputs=[],
        outputs=[log_panel, audio_player]
    )

if __name__ == "__main__":
    # 一鍵在 localhost:7860 發動本地網頁伺服器
    demo.launch(
        server_name="localhost", 
        server_port=7860, 
        inbrowser=True,
        theme=gr.themes.Soft(text_size="lg")
    )
