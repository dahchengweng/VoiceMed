import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.log_service import LogService
from app.services.config_service import ConfigService

def test_log_service():
    print("==== 📝 開始測試 LogService 全域日誌系統 ====")
    
    # 1. 驗證 Singleton
    log1 = LogService()
    log2 = LogService()
    print(f"Log 實例 1 位址: {id(log1)}")
    print(f"Log 實例 2 位址: {id(log2)}")
    assert log1 is log2, "❌ LogService 不是 Singleton！"
    print("✅ Singleton 單例驗證成功！")
    
    # 2. 測試寫入不同層級的日誌
    log1.info("這是一條系統啟動的 INFO 測試訊息。")
    log1.warning("這是一條警告測試訊息。")
    log1.error("這是一條模擬系統錯誤的 ERROR 測試訊息。")
    
    # 3. 驗證實體檔案是否存在
    config = ConfigService()
    log_file = config.get("storage.log_file", "medical_rag_builder.log")
    
    file_exists = os.path.exists(log_file)
    print(f"實體日誌檔案是否成功長出: {file_exists}")
    assert file_exists, "❌ 未能成功產出實體日誌檔案！"
    
    print("==== 🎉 LogService 全功能測試成功！ ====\n")

if __name__ == "__main__":
    test_log_service()
