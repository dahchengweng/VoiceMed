# app/views/gui_view_pyqt.py 最上方核心重構
import os
import sys

# 🎯【Windows DLL 污染終極防線】：強迫作業系統將 PyQt6 自身的二進位庫路徑提到最前線
try:
    import PyQt6
    pyqt6_dir = os.path.dirname(PyQt6.__file__)
    pyqt6_qt_dir = os.path.join(pyqt6_dir, "Qt6", "bin")
    
    if os.path.exists(pyqt6_qt_dir):
        # 強制注入 Windows 執行期 DLL 搜尋目錄（Python 3.8+ 專用天險）
        os.add_dll_directory(pyqt6_qt_dir)
        # 同步推入全域環境變數最前端，阻斷任何外部舊 Qt DLL 的干擾
        os.environ["PATH"] = pyqt6_qt_dir + os.path.pathsep + os.environ["PATH"]
except Exception as e:
    print(f"⚠️ [DLL防線提示] 自適應路徑修復未觸發: {e}")

# ─── 接下來才是你原本的 PyQt6 引入 ───
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QTextEdit, QProgressBar, 
                             QComboBox, QCheckBox, QTabWidget, QPushButton, QSlider)
from PyQt6.QtCore import Qt, pyqtSlot
import sounddevice as sd
from app.controllers.main_gui_controller import MainGUIController

import sys
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QTextEdit, QProgressBar, 
                             QComboBox, QCheckBox, QTabWidget, QPushButton, QSlider)
from PyQt6.QtCore import Qt, pyqtSlot
import sounddevice as sd
from app.controllers.main_gui_controller import MainGUIController

class MedicalRAGGUI(QMainWindow):
    """
    🎨 純粹的桌面呈現層 (View)。
    完全不碰商業邏輯與 Thread 控制，僅負責 UI 繪製與 Controller 信號接軌。
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("身心復健科雙工語音對話系統 (MVC 完全解耦版)")
        self.setMinimumSize(950, 650)
        
        # 1. 持有控制器實例
        self.controller = MainGUIController()
        
        # 2. 初始化 UI 排版與元件繪製
        self.init_ui()
        
        # 3. 綁定控制器的信號槽 (Signals & Slots Connection)
        self.connect_controller_signals()
        
        self.append_log_to_ui("✨ PyQt 獨立呈現層 View 加載完成。")

    def init_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        
        # 🚨 全局醫療安全天險固定標語
        emergency_label = QLabel("⚠️ 免責聲明：本系統為 AI 衛教諮詢。若有嚴重心理危機或急性創傷，請立即撥打 1925 安心專線 或 119 就醫！")
        emergency_label.setStyleSheet("color: white; background-color: #D32F2F; font-weight: bold; padding: 6px; font-size: 13px;")
        main_layout.addWidget(emergency_label)
        
        # 雙頁籤佈局
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)
        
        # ==========================================
        # 頁籤一：語音諮詢前台界面
        # ==========================================
        tab_chat = QWidget()
        chat_layout = QHBoxLayout(tab_chat)
        
        # 左側：大字體長輩友善歷史對話框
        left_box = QVBoxLayout()
        left_box.addWidget(QLabel("💬 暖心衛教對話視窗 (大字體長輩友善)"))
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.chat_display.setStyleSheet("font-size: 16px; line-height: 150%; padding: 10px;")
        left_box.addWidget(self.chat_display)
        chat_layout.addLayout(left_box, stretch=3)
        
        # 右側：硬體監測面板
        right_box = QVBoxLayout()
        
        right_box.addWidget(QLabel("🎤 輸入音訊硬體裝置選擇:"))
        self.combo_mic = QComboBox()
        mics = [f"{d['name']} ({i})" for i, d in enumerate(sd.query_devices()) if d['max_input_channels'] > 0]
        self.combo_mic.addItems(mics)
        right_box.addWidget(self.combo_mic)
        
        right_box.addWidget(QLabel("🎚️ 實時語音活動偵測 (VAD) 狀態:"))
        self.lbl_vad_state = QLabel("🔵 聽取中 (等待病患說話)")
        self.lbl_vad_state.setStyleSheet("font-size: 18px; font-weight: bold; color: #0288D1; padding: 5px;")
        right_box.addWidget(self.lbl_vad_state)
        
        right_box.addWidget(QLabel("📊 語音能量波動 (0 延遲 RMS):"))
        self.progress_rms = QProgressBar()
        self.progress_rms.setMaximum(100)
        right_box.addWidget(self.progress_rms)
        
        # 增加動態靈敏度滑桿調整
        right_box.addWidget(QLabel("⚙️ VAD 雜訊噪底限制 (Noise Floor):"))
        self.slider_noise = QSlider(Qt.Orientation.Horizontal)
        self.slider_noise.setRange(1, 50) # 代表 0.001 ~ 0.050
        self.slider_noise.setValue(10)
        self.slider_noise.valueChanged.connect(self.on_vad_params_changed)
        right_box.addWidget(self.slider_noise)
        
        right_box.addWidget(QLabel("📜 系統即時日誌追蹤:"))
        self.log_display = QTextEdit()
        self.log_display.setReadOnly(True)
        self.log_display.setStyleSheet("font-family: Consolas; font-size: 12px; background-color: #F5F5F5;")
        right_box.addWidget(self.log_display)
        
        # 全雙工引擎開關
        self.chk_engine = QCheckBox("🟢 啟動全雙工錄音喇叭引擎 (支援插嘴打斷)")
        self.chk_engine.setStyleSheet("font-weight: bold;")
        self.chk_engine.toggled.connect(self.on_engine_checkbox_toggled)
        right_box.addWidget(self.chk_engine)
        
        chat_layout.addLayout(right_box, stretch=2)
        self.tabs.addTab(tab_chat, "🎙️ 雙工語音對話前台")
        
        # ==========================================
        # 頁籤二：知識庫後台管理界面
        # ==========================================
        tab_manage = QWidget()
        manage_layout = QVBoxLayout(tab_manage)
        manage_layout.addWidget(QLabel("📂 本土醫療向量資料庫持久化管理"))
        
        self.btn_import = QPushButton("📦 一鍵將 rag_dataset 目錄下的語料批量匯入/另存至 ChromaDB")
        self.btn_import.setStyleSheet("padding: 12px; font-weight: bold; font-size: 14px;")
        self.btn_import.clicked.connect(self.on_import_button_clicked)
        manage_layout.addWidget(self.btn_import)
        
        manage_layout.addStretch()
        self.tabs.addTab(tab_manage, "🌐 知識庫管理與導出")

    def connect_controller_signals(self):
        """ 建立 View 與 Controller 的對齊通道 """
        self.controller.signal_append_log.connect(self.append_log_to_ui)
        self.controller.signal_update_chat.connect(self.update_chat_window_to_ui)
        self.controller.signal_update_vad_ui.connect(self.update_vad_status_to_ui)
        self.controller.signal_import_finished.connect(self.on_import_finished_from_db)

    # ─── UI 動作轉發槽 (View ➡️ Controller) ───
    def on_engine_checkbox_toggled(self, checked: bool):
        # 順便把當前滑桿參數送過去初始化
        self.on_vad_params_changed()
        self.controller.toggle_voice_engine(checked)

    def on_vad_params_changed(self):
        # 將前端整數滑桿值換算回小數噪底限制 (例如 10 換算成 0.01)
        floor_value = self.slider_noise.value() / 1000.0
        self.controller.sync_vad_settings(rms_floor=floor_value, silence_limit=0.4)

    def on_import_button_clicked(self):
        self.btn_import.setEnabled(False)
        self.btn_import.setText("⏳ 正在計算繁體特徵向量並寫入資料庫...")
        self.controller.execute_vector_import()

    # ─── UI 界面更新槽 (Controller ➡️ View) ───
    @pyqtSlot(str)
    def append_log_to_ui(self, text: str):
        self.log_display.append(text)

    @pyqtSlot(str, str)
    def update_chat_window_to_ui(self, role: str, content: str):
        if role == "user":
            self.chat_display.append(f"<b style='color:#0288D1;'>👵 病患：</b>{content}<br>")
        else:
            self.chat_display.append(f"<b style='color:#388E3C;'>🤖 溫暖助理：</b>{content}<br>")

    @pyqtSlot(str, int)
    def update_vad_status_to_ui(self, state: str, progress_value: int):
        # 更新即時能量條進度
        self.progress_rms.setValue(progress_value)
        
        # 依據背景 VAD 狀態切換前台文字與視覺色彩
        if state in ["RECORDING", "SILENT_WAIT"]:
            self.lbl_vad_state.setText("🔴 偵測到發聲！錄音中...")
            self.lbl_vad_state.setStyleSheet("font-size: 18px; font-weight: bold; color: #D32F2F;")
        else:
            self.lbl_vad_state.setText("🔵 聽取中 (等待病患說話)")
            self.lbl_vad_state.setStyleSheet("font-size: 18px; font-weight: bold; color: #0288D1;")

    @pyqtSlot(bool, str)
    def on_import_finished_from_db(self, success: bool, message: str):
        self.btn_import.setEnabled(True)
        self.btn_import.setText("📦 一鍵將 rag_dataset 目錄下的語料批量匯入/另存至 ChromaDB")
        self.append_log_to_ui(message)

# ─── 一鍵桌面 GUI 啟動防線 ───
if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # 🎯 關鍵修正：PyQt6 已內建 DPI 自適應，若要微調請用最安全、不碰觸舊 C++ 屬性的防線
    app.setStyle('Fusion') # 使用跨平台高相容性 Fusion 風格，防範 Windows 主題 DLL 衝突
    
    gui = MedicalRAGGUI()
    gui.show()
    sys.exit(app.exec())
