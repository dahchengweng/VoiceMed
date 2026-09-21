import sys
import os
# 將專案根目錄加入路徑
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ollama_service import OllamaService

def test_ollama_service():
    print("==== 開始測試 OllamaService ==== ")
    
    # 1. 驗證 Singleton
    ollama1 = OllamaService()
    ollama2 = OllamaService()
    print(f"Ollama 實例 1 位址: {id(ollama1)}")
    print(f"Ollama 實例 2 位址: {id(ollama2)}")
    assert ollama1 is ollama2, "OllamaService 不是 Singleton！"
    print("Singleton 驗證成功！")
    
    # 顯示目前讀取到的設定值
    print(f"目前使用的模型: {ollama1.model_name}")
    print(f"目前使用的 API 網址: {ollama1.api_url}")
    
    # 2. 測試真實的生成能力
    test_title = "如何預防五十肩復發？"
    test_content = "五十肩在醫學上稱為黏連性肩關節囊炎。要預防復發，患者日常可以做關節伸展運動，例如手指爬牆運動、拉皮帶運動。運動時應保持溫和，避免過度拉扯造成二次發炎，且洗澡後肌肉放鬆時練習效果最佳。"
    
    print("\n正在發送請求至本地 Ollama (這可能需要一點時間)...")
    response_text = ollama1.generate_qa(test_title, test_content)
    
    print("\n--- LLM 回傳原始結果展示 ---")
    print(response_text)
    
    # 驗證是否有基本的回傳內容
    assert "Error" not in response_text, "Ollama 呼叫失敗！"
    assert len(response_text) > 0, "LLM 回傳內容為空"
    
    print("\n==== OllamaService 測試成功 ====")

if __name__ == "__main__":
    test_ollama_service()
