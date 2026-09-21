import time
from app.services.config_service import ConfigService
from app.services.discovery_service import DiscoveryService
from app.services.log_service import LogService
from app.controllers.dataset_controller import DatasetController
from app.views.console_view import ConsoleView

def main():
    # 初始化日誌單例
    log = LogService()
    
    log.info("==================================================================")
    log.info("🚀 台灣本土醫療 RAG 全自動知識庫建置系統 - 日誌追蹤商用版啟動 🚀")
    log.info("==================================================================")
    
    config = ConfigService()
    discoverer = DiscoveryService()
    controller = DatasetController()
    
    unique_tasks = {}
    
    # 階段 1：讀取靜態配置
    manual_sources = config.get("crawler.sources", [])
    if manual_sources:
        log.info(f"📦 [階段 1] 讀取手動配置，加載 {len(manual_sources)} 個靜態網址...")
        for src in manual_sources:
            url = src.get("url")
            category = src.get("category")
            if url and category:
                unique_tasks[url.strip().rstrip('/')] = category.strip()

    # 階段 2：執行網址探索
    discovery_seeds = config.get("crawler.discovery_seeds", [])
    if discovery_seeds:
        log.info("🌐 [階段 2] 啟動全自動搜索網路引擎，開始掃描種子分頁...")
        for idx, seed in enumerate(discovery_seeds, 1):
            list_url = seed.get("list_url")
            category = seed.get("category")
            match_pattern = seed.get("match_pattern", "/article/")
            
            if not list_url or not category:
                continue
                
            log.info(f" 🕵️ 正在掃描種子 [{idx}/{len(discovery_seeds)}]: {list_url} (科別: {category})")
            found_urls = discoverer.discover_links(list_url, match_pattern)
            log.info(f"    👉 探索完畢！該頁面全自動發現了 {len(found_urls)} 篇醫療文章連結。")
            
            for url in found_urls:
                clean_url = url.strip().rstrip('/')
                if clean_url not in unique_tasks:
                    unique_tasks[clean_url] = category.strip()

    total_tasks = len(unique_tasks)
    if total_tasks == 0:
        log.error("❌ config.json 中沒有配置任何來源，系統終止。")
        return
        
    log.info(f"📋 任務池建置完成！共計有 {total_tasks} 篇文章等待下載與大模型提煉處理。")
    log.info("🤖 開始執行無人值守流水線...")
    
    success_count = 0
    fail_count = 0
    
    for current_idx, (url, category) in enumerate(unique_tasks.items(), 1):
        log.info(f"🔄 正在處理任務 [{current_idx}/{total_tasks}] (科別: {category}) -> 網址: {url}")
        
        start_time = time.time()
        result = controller.build_qa_dataset(url, category)
        
        if result["status"] == "success":
            ConsoleView.render_success(result["data"])
            log.info(f"   ✅ 任務 [{current_idx}] 成功！已自動合併入該科別語料集。")
            success_count += 1
        else:
            log.error(f"   ❌ 任務 [{current_idx}] 失敗！詳細原因: {result['message']}")
            fail_count += 1
            
        log.info(f"   ⏱️ 本次任務耗時: {time.time() - start_time:.2f} 秒")
        time.sleep(0.5)
        
    log.info("==================================================================")
    log.info("🎉 醫療衛教知識庫全自動建置流水線執行完畢！")
    log.info(f"📊 統計報告 -> 成功: {success_count} 篇 | 失敗: {fail_count} 篇")
    log.info(f"📂 儲存路徑: [{config.get('storage.rag_dataset', 'rag_dataset')}/]")
    log.info("==================================================================")

if __name__ == "__main__":
    main()
