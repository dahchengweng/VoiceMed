import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.config_service import ConfigService
from app.services.discovery_service import DiscoveryService

def test_auto_discovery():
    print("==== 🌐 開始測試 DiscoveryService 全自動文章搜索器 ====")
    
    config = ConfigService()
    discoverer = DiscoveryService()
    
    # 讀取種子列表頁
    seeds = config.get("crawler.discovery_seeds", [])
    assert len(seeds) > 0, "config.json 中沒有設定探索種子頁面！"
    
    seed = seeds[0]
    print(f"🎯 目標種子列表網址: {seed['list_url']}")
    print(f"🏷️ 預定醫療科別: {seed['category']}")
    
    # 執行全自動探索
    found_urls = discoverer.discover_links(seed['list_url'], seed['match_pattern'])
    
    print("\n--- 🕵️‍♂️ 搜索發現報告 ---")
    print(f"✅ 系統在該頁面全自動發現了 {len(found_urls)} 篇符合條件的文章！")
    
    if found_urls:
        print("\n👇 探索到的前 5 篇文章網址展示:")
        for idx, url in enumerate(found_urls[:5], 1):
            print(f"   [{idx}] {url}")
            
    assert len(found_urls) > 0, "未能搜索到任何文章，可能網頁結構改變或 match_pattern 錯誤"
    print("\n==== 🎉 DiscoveryService 測試成功！ ====")

if __name__ == "__main__":
    test_auto_discovery()
