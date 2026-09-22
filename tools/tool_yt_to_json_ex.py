# tool_yt_to_json.py
import os
import json
import subprocess
from app.services.config_service import ConfigService
from app.services.ollama_qa_service import OllamaQaService
from app.services.opencc_service import OpenccService

try:
    from faster_whisper import WhisperModel
except ImportError:
    print("❌ 執行失敗：請先在終端機安裝: pip install faster-whisper")

def get_youtube_urls(txt_path: str) -> list:
    urls = []
    if not os.path.exists(txt_path):
        return urls
    with open(txt_path, "r", encoding="utf-8") as f:
        raw_urls = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]
    for url in raw_urls:
        if "list=" in url:
            try:
                print(f"   🔍 正在呼叫 yt-dlp 解析播放清單: {url}")
                result = subprocess.run(
                    ["yt-dlp", "--flat-playlist", "--get-id", "--no-check-certificates", url], 
                    capture_output=True, text=True, check=True, encoding="utf-8"
                )
                video_ids = result.stdout.strip().split("\n")
                for vid in video_ids:
                    clean_id = vid.strip()
                    if clean_id: 
                        # 🎯 核心修正：精準拼接 YouTube 標準影片網址
                        full_video_url = f"https://www.youtube.com/watch?v={clean_id}"
                        urls.append(full_video_url)
                        print(f"      🔗 解析成功 -> {full_video_url}")
            except Exception as e:
                print(f"   ⚠️ 解析播放清單失敗 ({e})，改為加入原網址。")
                urls.append(url)
        else:
            urls.append(url)
    return list(dict.fromkeys(urls))

def download_youtube_audio(url: str, output_template="tmp_audio") -> str:
    out_path = f"{output_template}.mp3"
    if os.path.exists(out_path): 
        try: os.remove(out_path)
        except: pass
    
    # 🎯 穩定度修正：引入多重防禦參數，確保不會因為單一影片失聯而崩潰
    cmd = [
        "yt-dlp", 
        "-x", 
        "--audio-format", "mp3", 
        "--audio-quality", "5", 
        "--no-check-certificates", 
        "--no-abort-on-error", 
        "-o", output_template, 
        url
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        if os.path.exists(out_path): 
            return out_path
    except Exception as e:
        print(f"   ❌ yt-dlp 下載失敗: {e}")
    return ""

def transcribe_audio_to_text(audio_path: str, model_path: str) -> str:
    try:
        model = WhisperModel(model_path, device="cpu", compute_type="float32")
        segments, info = model.transcribe(audio_path, beam_size=5)
        text_list = [segment.text for segment in segments]
        return "".join(text_list)
    except Exception as e:
        print(f"   ❌ Whisper 轉錄發生異常: {e}")
        return ""

def main():
    print("==================================================")
    print("🎬 啟動：YouTube 語音轉錄與確切繁體中文問答建庫工具")
    print("==================================================")

    config = ConfigService()
    ollama_qa = OllamaQaService()
    opencc_service = OpenccService()
    
    whisper_path = config.get("ASR.model_path", "D:/development/localmodels/faster-whisper-medium")
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    yt_dir = os.path.join(base_dir, "yt_link")
    output_dir = os.path.join(base_dir, "rag_dataset")
    os.makedirs(output_dir, exist_ok=True)

    print(f"📂 檢查輸入目錄: {yt_dir}")
    if not os.path.exists(yt_dir):
        print(f"❌ 錯誤：找不到存放 YouTube 清單的【{yt_dir}】資料夾，請先建立它。")
        return
        
    txt_files = [os.path.join(yt_dir, f) for f in os.listdir(yt_dir) if f.endswith(".txt")]
    print(f"📄 找到的文字檔列表: {[os.path.basename(f) for f in txt_files]}")
    
    if not txt_files:
        print(f"⚠️ 警告：在【{yt_dir}】資料夾下沒有找到任何符合的 .txt 檔案。")
        return

    print(f"🚀 系統偵測到有 {len(txt_files)} 個影片分類清單待處理...")

    for txt_path in txt_files:
        base_name = os.path.basename(txt_path)
        category = os.path.splitext(base_name)[0]
        
        print(f"\n==================================================")
        print(f"📂 正在處理分類文字檔: {base_name} --> 識別分類為: 【{category}】")
        print(f"==================================================")
        
        urls = get_youtube_urls(txt_path)
        if not urls:
            print(f"ℹ️  {base_name} 內容為空或無有效網址，跳過。")
            continue
            
        print(f"🎯 分析完畢，該分類共計包含 {len(urls)} 個影片網址等待處理。")
        all_qa_pairs = []

        for idx, url in enumerate(urls, 1):
            print(f"\n⚡ [{category}] 專案進度: [{idx}/{len(urls)}] 處理網址: {url}")
            
            audio_file = download_youtube_audio(url, os.path.join(base_dir, f"tmp_{category}_{idx}"))
            if not audio_file: 
                print("   ⚠️ 下載音檔失敗，跳過此影片。")
                continue

            print(f"\n⚡ [{category}] 專案進度: [{idx}/{len(urls)}] 處理翻譯為繁體中文: {url}")    
            raw_transcript = transcribe_audio_to_text(audio_file, whisper_path)
            if os.path.exists(audio_file): 
                try: os.remove(audio_file)
                except: pass
                
            if not raw_transcript.strip(): 
                print("   ⚠️ 轉錄文本為空，跳過此影片。")
                continue

            print(f"\n⚡ [{category}] 專案進度: [{idx}/{len(urls)}] 清洗文字並準備存入 {url}")        
            clean_transcript = opencc_service.to_taiwan_traditional(raw_transcript)
            
            print(f"   🤖 提交大模型處理中...")
            title_tag = f"YouTube 影片({url}) 衛教轉錄稿"
            raw_qa_json = ollama_qa.generate_bulk_qa(title=title_tag, content=clean_transcript)
            
            try:
                clean_qa_json = opencc_service.to_taiwan_traditional(raw_qa_json)
                raw_data = json.loads(clean_qa_json)
                
                if isinstance(raw_data, list):
                    current_video_qa = []
                    for qa in raw_data:
                        if isinstance(qa, dict):
                            qa["question"] = opencc_service.to_taiwan_traditional(qa.get("question", ""))
                            qa["answer"] = opencc_service.to_taiwan_traditional(qa.get("answer", ""))
                            qa["source_url"] = url
                            all_qa_pairs.append(qa)
                            current_video_qa.append(qa)
                    if current_video_qa:
                        file_path = os.path.join(output_dir,f"{category}.json")
                        existing_data = {
                            "category":category,
                            "title": f"{category}綜合衛教知識庫",
                            "source_url":f"Youtube{base_name}",
                            "qa_pairs":[]
                        }
                        if os.path.exists(file_path):
                            try:
                                with open(file_path,"r",encoding="utf-8") as f:
                                    existing_data = json.load(f)
                            except Exception as e:
                                print(f"沒有存在{file_path}")
                        existing_data["qa_pairs"].extend(current_video_qa) 
                        with open(file_path,"w",encoding="utf-8") as f:
                            json.dump(existing_data,f,ensure_ascii=False,indent=2)                       
                    print(f"   ✅ 成功生成 {len(raw_data)} 組『確切繁體』問答對。")
            except Exception as e:
                print(f"   ❌ 解析 JSON 失敗: {e}")

    print("\n==================================================")
    print("🏁 [YouTube 轉 JSON 工具] 所有多媒體清單處理完畢！")
    print("==================================================")

if __name__ == "__main__":
    main()
