import os
import json

class ConfigService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ConfigService, cls).__new__(cls)
            cls._instance._load_config()
        return cls._instance

    def _load_config(self):
        """ 讀取根目錄下的 config.json 檔案 """
        # 尋找根目錄下的 config.json 位置
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        config_path = os.path.join(base_dir, "config.json")
        
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"找不到設定檔：{config_path}，請確認檔案是否存在。")
            
        with open(config_path, "r", encoding="utf-8") as f:
            self._config_data = json.load(f)

    def get(self, key_path: str, default=None):
        """ 
        使用點號(.)安全取得巢狀設定值。
        範例: config.get("ollama.model_name") 
        """
        keys = key_path.split(".")
        value = self._config_data
        
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default
