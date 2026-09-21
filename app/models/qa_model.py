from pydantic import BaseModel
from typing import List

class QAItem(BaseModel):
    question: str
    answer: str

class QADataset(BaseModel):
    source_url: str
    category: str  # 身心科 或 復健科
    title: str
    qa_pairs: List[QAItem]
