# app/views/gui_view_gradio.py
import os
import sys

# 絕對路徑自適應防線
current_file_path = os.path.abspath(__file__)
project_root = os.path.dirname(os.path.dirname(os.path.dirname(current_file_path)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import gradio as gr
from app.controllers.gradio_gui_controller import GradioGUIController

# 持有完全解耦的全新控制器
gui_controller = GradioGUIController()

with gr.Blocks(title="身心復健科前台語音諮詢助理") as demo:
    
    gr.Markdown(
        """
        # 🏥 台灣本土身心科與復健科前台諮詢機器人
        ⚠️ **免責聲明與護理求助防線**：本系統為 AI 醫療衛教諮詢助理。若您目前有嚴重的心理危機、自殘傾向或急性身體創傷，**請立刻尋求現場護理人員協助，或直接撥打 1925 安心專線 / 119 就醫**！
        """
    )
    
    # 前端網頁原生音訊放音天險
    hidden_audio_player = gr.Audio(visible=False, autoplay=True)
    
    # ─── 🏥 迎賓按鈕區塊 ───
    with gr.Row() as welcome_card:
        with gr.Column(scale=1):
            gr.Markdown("### 👵 歡迎前來就診與諮詢\n請點擊下方藍色大按鈕，即可啟動暖心護理語音導引服務。")
            btn_start_welcome = gr.Button("🏥 點擊啟動護理語音諮詢服務", variant="primary", size="lg")
    
    # ─── 💬 核心連續多輪諮詢專區 ───
    with gr.Row(visible=False) as main_chat_core:
        with gr.Column(scale=3):
            chatbot = gr.Chatbot(label="🏥 護理衛教諮詢歷史紀錄", height=450)
            
        with gr.Column(scale=2) as col_input:
            # 麥克風音訊組件
            audio_input = gr.Audio(
                label="🎤 請對著麥克風開始說話 (支援無限多輪連續錄音)", 
                sources=["microphone"], 
                type="filepath"
            )
            btn_submit = gr.Button("🧠 提交給前台諮詢大腦", variant="primary")
            
            st_logs = gr.HTML(
                label="📜 前台機器人即時運作狀態跑馬燈", 
                value="<div style='font-family:Consolas; background:#222; color:#0f0; padding:10px; border-radius:5px; height:180px; overflow-y:auto;'>✨ 系統待命：等待病患語音輸入...</div>"
            )

    # ─── 🚀 核心連續多輪連鎖事件綁定 ───
    
    # 1. 點擊按鈕迎賓
    def handle_welcome_click_flow():
        log_html = gui_controller.play_welcome_speech()
        return gr.update(visible=False), gr.update(visible=True), log_html

    btn_start_welcome.click(
        fn=handle_welcome_click_flow,
        inputs=[],
        outputs=[welcome_card, main_chat_core, st_logs]
    )

    # 2. 處理病患語音發問 (🎯 核心多輪重構點)
    def UI_stream_bridge(audio, hist, log_txt):
        # 調用後台健康的控制器管線
        for h, l in gui_controller.handle_voice_chat_pipeline(audio, hist, log_txt):
            html_log = f"<div style='font-family:Consolas; background:#222; color:#0f0; padding:10px; border-radius:5px; height:180px; overflow-y:auto; font-size:12px; line-height:140%;'>{l.replace(chr(10), '<br>')}</div>"
            yield h, html_log

    # 🎯【無限多輪天險】：當用戶按下提交按鈕的同一毫秒，
    # 網頁立刻發動全自動重置，將前端的 audio_input 框暴力清空為 None (gr.update(value=None))！
    # 這行事件鏈會強迫網頁在提交後「秒速彈回藍色麥克風按鈕」，讓長輩不必點擊 X 就能直接開始錄下一題！
    btn_submit.click(
        fn=UI_stream_bridge, 
        inputs=[audio_input, chatbot, gr.State("")], 
        outputs=[chatbot, st_logs]
    ).then(
        fn=lambda: gr.update(value=None),
        inputs=[],
        outputs=[audio_input]
    )

    # ---- 頁籤二：知識庫管理與導出 ----
    with gr.Row(visible=False):
        btn_import = gr.Button("📦 一鍵匯入向量庫")

if __name__ == "__main__":
    demo.launch(
        server_name="localhost", 
        server_port=7860, 
        inbrowser=True,
        theme=gr.themes.Soft(text_size="lg")
    )
