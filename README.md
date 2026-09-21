# 🎙️ 台灣本土身心與復健科 RAG 全自動語音對話系統 (Commercial Architecture)

本專案是一套專為台灣醫療環境（身心科與復健科）量身打造的**前台服務型雙工語音對話機器人系統**。系統嚴格遵循 **MVC (Model-View-Controller)** 開發模式與 **Singleton (單例模式)** 服務架構，具備零延遲的語音活動偵測 (VAD)、回音消除 (AEC) 智慧插嘴打斷 (Barge-in) 機制，並完整適應台灣政府公家機關網站之 SSL 憑證安全通道。

後台提供全自動網址探索器，能自動擴充醫學語料，經由本地端大模型精煉、清洗、去噪與簡繁術語轉換後，大批量匯入 ChromaDB 向量庫，為前端提供高度在地化、暖心且精準的語音衛教諮詢。

---

## ✨ 核心技術亮點

- **🏭 工業級 MVC + Singleton 架構**：全域設定、網路爬蟲、Ollama 推論、ChromaDB 向量檢索、Whisper 語音辨識、Log 日誌及硬體引擎皆實現嚴謹的單例模式，生命週期穩定，防止執行緒抖動。
- **🕵️‍♂️ 全自動網址探索流水線**：給定分類首頁種子（如健康九九+、心快活、醫學會），系統自動掃描並探索數十篇核心衛教長文，無人值守自動批次轉化。
- **🧠 本地 Ollama 格式防禦與簡繁轉換**：啟用強制 JSON 模式與 OpenCC (`s2twp`) 臺灣術語在地化優化，並內建 3 次彈性過載重試，徹底根治開源模型 Output 截斷與字元空白問題。
- **🎛️ AEC 全雙工硬體引擎**：基於 `sounddevice` 實現低延遲硬體回呼，內部自動進行 24KHz 至 16KHz 重採樣，音訊切塊投放，杜絕多執行緒卡死。
- **⚡ 智慧插嘴即停天險 (Barge-in)**：偵測到顧客開口發聲的瞬間，就地攔截並清空喇叭播放佇列，重置異步大腦狀態機，實現極致自然的對話體驗。
- **📊 執行緒隔離前端 View**：第一階段基於 PyQt6 實現主執行緒隔離，UI 計時器定時刷新，大腦工作線程 (`QThread`) 異步運行，保證畫面與能量條絲滑不卡死。

---

## 📂 專案目錄結構

```text
medical_rag_builder/
│
├── app/
│   ├── __init__.py
│   ├── models/
│   │   └── qa_model.py          # Pydantic 強型別資料結構校驗
│   ├── views/
│   │   └── gui_view_pyqt.py     # PyQt6 0延遲流暢桌面呈現層
│   ├── controllers/
│   │   ├── dataset_controller.py # 語料管道核心調度與清洗
│   │   └── gui_brain_worker.py  # 專屬 PyQt 的異步大腦工作執行緒 (QThread)
│   └── services/
│       ├── config_service.py    # 全域設定檔動態單例
│       ├── crawler_service.py   # 台灣政府網站憑證相容爬蟲
│       ├── discovery_service.py # 全自動文章探索搜索器
│       ├── log_service.py       # 帶有時間戳記的檔案與控制台日誌
│       ├── ollama_service.py    # 本地大模型推論與強效清洗
│       ├── opencc_service.py    # 簡繁臺灣常用醫學術語轉換
│       └── vector_service.py    # bge-m3 專用向量庫管理服務
│
├── tests/                       # 嚴謹的獨立模組功能測試資料夾
│   ├── test_config.py
│   ├── test_crawler.py
│   ├── test_discovery.py
│   ├── test_log.py
│   ├── test_ollama.py
│   ├── test_speech.py
│   └── test_vector.py
│
├── config.json                  # 全系統外部環境設定參數中心
├── pyproject.toml               # 現代化 Python 專案構建與依賴管理標準
└── main.py                      # 全自動語料生成管道一鍵啟動入口
```

---

## 🛠️ 環境安裝與快速開始

### 1. 系統依賴要求
專案語音轉錄核心需要 `FFmpeg` 音訊解碼器：
- **Windows**: `scoop install ffmpeg` 或至官網下載並配置環境變數。
- **Mac**: `brew install ffmpeg`

### 2. 下載本地 Ollama 模型
請確保後台啟動了 [Ollama](https://ollama.com)，並下載對話與向量專用模型：
```bash
ollama run qwen2.5:7b-instruct-q4_K_M
ollama pull bge-m3:latest
```

### 3. 安裝 Python 依賴環境
```bash
# 複製專案
git clone https://github.com
cd medical_rag_builder

# 安裝所需核心套件
pip install -e .
```

---

## 🏃‍♂️ 流水線運行指南

### 運作第一階段：全自動語料提煉與合併
打開 `config.json` 設定好種子網址後，執行主流水線：
```bash
python main.py
```
*系統將會自動在根目錄產出 `rag_dataset/身心科.json` 與 `rag_dataset/復健科.json`。*

### 運作第二階段：持久化匯入向量資料庫
單獨執行資料庫建置與模糊匹配測試：
```bash
python tests/test_vector.py
```

### 運作第三階段：啟動全雙工桌面諮詢前台 GUI
啟動絲滑不卡死的 PyQt6 語音對話前台：
```bash
python app/views/gui_view_pyqt.py
```

---

## 🤝 貢獻指南
歡迎前來提交 Issue 或 Pull Request 來優化更進一步的 Web 移植方案（如 Streamlit、Gradio）或對話腳本狀態機設計！
