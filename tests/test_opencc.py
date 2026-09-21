import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.opencc_service import OpenccService

def test_opencc_conversion():
    print("==== 🇨🇳 ➡️ 🇹🇼 開始測試 OpenccService 簡繁轉換 ====")
    
    # 1. 驗證 Singleton
    cc1 = OpenccService()
    cc2 = OpenccService()
    assert cc1 is cc2, "OpenccService 不是 Singleton！"
    print("✅ Singleton 單例驗證成功！")
    
    # 2. 測試簡體醫療文字轉換
    sample_simplified = '[{"question": "我開口時會有喀喀聲，這是怎麼回事？", "answer": "這可能是顳顎關節障礙，關節周圍肌肉緊繃或關節盤移位引起。"}]'
    
    print(f"\n原始簡體字串:\n{sample_simplified}")
    
    result_traditional = cc1.to_taiwan_traditional(sample_simplified)
    
    print(f"\n轉換後的台灣繁體字串:\n{result_traditional}")
    
    # 檢查是否成功轉換核心字眼
    assert "顳顎關節障礙" in result_traditional
    assert "緊繃" in result_traditional
    
    print("\n==== 🎉 OpenccService 測試成功！ ====")

if __name__ == "__main__":
    test_opencc_conversion()
