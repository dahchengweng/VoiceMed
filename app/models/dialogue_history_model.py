# app/models/dialogue_history_model.py
import os
import time
import json
from pydantic import BaseModel, Field
from app.services.log_service import LogService
from app.services.config_service import ConfigService

class ChatTurn(BaseModel):
    role: str = Field(..., description="user 或 assistant")
    content: str = Field(..., description="對話文本內容")

class DialogueSession(BaseModel):
    session_id: int = Field(default_factory=lambda: int(time.time()))
    last_updated: str = Field(default_factory=lambda: time.strftime("%Y-%m-%d %H:%M:%S"))
    dialogue_count: int = 0
    turns: list[ChatTurn] = []

class DialogueHistoryModel:
    """
    📂 醫療對話歷史紀錄持久化模型 (Model)。
    完全接管多輪記憶的磁碟 I/O 業務，確保資料結構強型別安全。
    """
    def __init__(self):
        self.config = ConfigService()
        self.log = LogService()
        self.output_dir = self.config.get("storage.output_dir", "output_datasets")
        
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def persist_session_to_disk(self, history_list: list):
        """ 🔒 記憶寫入天險：全自動將前端 history 陣列經由 Pydantic 校驗後硬存成實體 JSON """
        try:
            # 轉換為強型別結構
            turns_objects = [ChatTurn(role=turn["role"], content=turn["content"]) for turn in history_list]
            session_data = DialogueSession(
                dialogue_count=len(turns_objects),
                turns=turns_objects
            )
            
            save_path = os.path.join(self.output_dir, "patient_chat_session.json")
            
            # 使用 Pydantic 的 model_dump_json 進行標準化序列化輸出
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(session_data.model_dump_json(indent=2))
                
            self.log.info(f"💾 [Model] 多輪對話歷史紀錄已通過 Pydantic 校驗，安全硬存至: {save_path}")
            return True
        except Exception as e:
            self.log.error(f"🚨 [Model] 寫入實體硬碟時結構校驗崩潰: {str(e)}")
            return False
