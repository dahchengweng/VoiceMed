import os
import json
from app.services.config_service import ConfigService

class ConsoleView:
    @staticmethod
    def render_success(dataset_dict: dict):
        """ 渲染成功訊息並將問答自動歸類合併至 身心科.json 或 復健科.json """
        config = ConfigService()
        rag_dir = config.get("storage.rag_dataset", "rag_dataset")
        
        # 1. 自動建立 RAG 專屬的資料夾
        if not os.path.exists(rag_dir):
            os.makedirs(rag_dir)
            
        print("\n" + "="*20 + " 成功建立醫療問答資料集 " + "="*20)
        print(f"【文章標題】: {dataset_dict['title']}")
        print(f"【醫療分類】: {dataset_dict['category']}")
        print(f"【來源網址】: {dataset_dict['source_url']}")
        print("-" * 64)
        
        for i, qa in enumerate(dataset_dict['qa_pairs'], 1):
            print(f"  💬 Q{i}: {qa['question']}")
            print(f"  🔊 A{i}: {qa['answer']}")
            print("-" * 64)
            
        # 2. 核心合併邏輯：直接以 category (例如: 身心科 / 復健科) 作為檔名
        filename = f"{dataset_dict['category']}.json"
        file_path = os.path.join(rag_dir, filename)
        
        existing_qa_pairs = []
        
        # 3. 如果該科別的 JSON 檔已經存在，先讀取出來準備追加
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
                    existing_qa_pairs = existing_data.get("qa_pairs", [])
            except Exception as e:
                print(f"⚠️ 讀取現有舊檔失敗，將重新建立檔案。錯誤: {str(e)}")

        # 4. 將本次任務新生成的問答對追加到舊的陣列後面
        for new_qa in dataset_dict['qa_pairs']:
            # 簡單的去重複檢查：如果問題完全一模一樣就不重複塞入
            if not any(item['question'] == new_qa['question'] for item in existing_qa_pairs):
                existing_qa_pairs.append(new_qa)
        
        # 5. 組裝大檔案結構（保留大結構，且將問答對集中）
        merged_dataset = {
            "category": dataset_dict['category'],
            "title": f"{dataset_dict['category']}綜合衛教知識庫",
            "source_url": "多個本土權威衛教網站來源合併",
            "qa_pairs": existing_qa_pairs
        }
        
        # 6. 持久化寫回檔案
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(merged_dataset, f, ensure_ascii=False, indent=2)
            
        print(f"🎉 知識已成功自動合併至: {file_path} (目前共累積 {len(existing_qa_pairs)} 組問答)")
        print("="*64 + "\n")

    @staticmethod
    def render_error(message: str):
        """ 渲染錯誤訊息 """
        print(f"\n❌ [系統執行錯誤]: {message}\n")
