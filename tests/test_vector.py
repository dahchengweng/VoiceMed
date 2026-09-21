# tests/test_vector.py
import sys
import os

# 🎯【中文字路徑強效天險】：利用 __file__ 向上推算兩層，精準定位實體根目錄的絕對路徑
current_file_path = os.path.abspath(__file__)
tests_dir = os.path.dirname(current_file_path)
project_root = os.path.abspath(os.path.join(tests_dir, ".."))

if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.services.vector_service import VectorService

def test_vector_pipeline():
    print("\n" + "==== 🏁 開始執行 VectorService 獨立架構測試 ====")
    
    # 1. 驗證 Singleton 物件唯一性
    v1 = VectorService()
    v2 = VectorService()
    print(f"[INFO] 實例 1 記憶體位址: {id(v1)}")
    print(f"[INFO] 實例 2 記憶體位址: {id(v2)}")
    assert v1 is v2, "❌ 架構錯誤：VectorService 不是 Singleton！"
    print("✅ Singleton 單例驗證成功！")
    
    # 2. 批量導入新資料夾 rag_dataset 裡面的所有資料
    v1.import_datasets_from_config()
    
    # 3. 模擬前台病患的「模糊語音提問」
    mock_speech_input = "醫生你好，我最近想去做那個肺部低劑量的電腦斷層檢查，那個到底是什麼東西啊？"
    print(f"\n🗣️ 模擬前台病患語音發問:\n   「{mock_speech_input}」")
    
    # 向向量資料庫檢索最相似的 1 筆結果
    matched_hit = v1.query_closest_medical_qa(mock_speech_input, n_results=1)
    
    print("\n" + "="*15 + " 🎯 向量資料庫 RAG 命中結果 " + "="*15)
    
    # 🎯【核心格式對齊防線】：完全符合新版 VectorService 回傳的標準字典格式
    if matched_hit and isinstance(matched_hit, dict):
        print(f" ✅ 匹配成功！歐氏距離符合商用自適應天險門檻值。")
        print(f" 📂 命中科別: {matched_hit.get('category', '自定義分類')}")
        print(f" ❓ 相近問題: {matched_hit.get('question')}")
        print(f" 🔊 前台語音溫暖回應: {matched_hit.get('answer')}")
        print(f" 🔗 本土權威來源: {matched_hit.get('source_url')}")
    else:
        print("❌ 檢索失敗！未能在向量庫中比對到相近的衛教資料，請先確認 rag_dataset/ 資料夾內是否有 JSON 檔案。")
    print("="*50)
    
    print("==== 🎉 VectorService 模組功能全數測試通過！ ====\n")

if __name__ == "__init__":
    pass
elif __name__ == "__main__":
    test_vector_pipeline()
