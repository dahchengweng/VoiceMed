import os
import sys
import logging
from app.services.config_service import ConfigService

class LogService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(LogService, cls).__new__(cls)
            cls._instance._init_logger()
        return cls._instance

    def _init_logger(self):
        """ 初始化全域日誌配置，同時輸出至控制台與實體檔案 """
        config = ConfigService()
        log_filename = config.get("storage.log_file", "medical_rag_builder.log")
        
        # 建立 Logger 根對象
        self.logger = logging.getLogger("MedicalRAGBuilder")
        self.logger.setLevel(logging.INFO)
        
        # 防止重複貼上 Handler 導致重複列印
        if not self.logger.handlers:
            # 定義日誌標準格式 (含時間、日誌等級、訊息)
            formatter = logging.Formatter(
                '[%(asctime)s] [%(levelname)s] %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            
            # 1. 檔案日誌處理器
            file_handler = logging.FileHandler(log_filename, encoding='utf-8')
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
            
            # 2. 終端機控制台處理器
            stream_handler = logging.StreamHandler(sys.stdout)
            stream_handler.setFormatter(formatter)
            self.logger.addHandler(stream_handler)

    def info(self, message: str):
        self.logger.info(message)

    def warning(self, message: str):
        self.logger.warning(message)

    def error(self, message: str):
        self.logger.error(message)
