import sys
import os
# 將專案根目錄加入路徑，確保可以 import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.config_service import ConfigService

def test_config_singleton():
    print("==== 開始測試 ConfigService Singleton ====")
    
    # 1. 實例化兩個物件，驗證是否為同一個記憶體位址
    config1 = ConfigService()
    config2 = ConfigService()
    
    print(f"Config 實例 1 記憶體位址: {id(config1)}")
    print(f"Config 實例 2 記憶體位址: {id(config2)}")
    
    is_singleton = config1 is config2
    print(f"是否為同一個實例 (Singleton 驗證): {is_singleton}")
    assert is_singleton, "ConfigService 不是 Singleton！"

    # 2. 測試讀取欄位
    model_name = config1.get("ollama.model_name")
    crawler_timeout = config1.get("crawler.timeout")
    fake_value = config1.get("ollama.non_exist_key", "預設值")
    
    print(f"讀取 ollama.model_name: {model_name}")
    print(f"讀取 crawler.timeout: {crawler_timeout}")
    print(f"讀取不存在的欄位 (預期回傳預設值): {fake_value}")
    
    assert model_name == "qwen2.5:7b-instruct-q4_K_M"
    assert crawler_timeout == 120
    assert fake_value == "預設值"
    
    print("==== ConfigService 測試成功 ====\n")

if __name__ == "__main__":
    test_config_singleton()
