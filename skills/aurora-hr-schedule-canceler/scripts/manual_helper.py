#!/usr/bin/env python3
import os
"""
手動輔助工具 - 開啟瀏覽器並登入，讓使用者手動操作
"""

import asyncio
from playwright.async_api import async_playwright

LOGIN_URL = "https://ih5667-login.aoacloud.com.tw/Home/DeskAuthIndex"
PAGE_URL = "https://erp3.aoacloud.com.tw/HR/HRHB007S00.aspx"

USERNAME = "bibo1243"
PASSWORD = os.environ.get("AURORA_HR_USER", "")

async def main():
    print("🚀 啟動瀏覽器...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            slow_mo=100
        )
        print("✅ 瀏覽器已啟動")
        
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="zh-TW"
        )
        page = await context.new_page()
        
        # 登入
        print("\n🔐 登入中...")
        await page.goto(LOGIN_URL)
        await page.fill("#login_name", USERNAME)
        await page.fill("#password", PASSWORD)
        await page.click("#loginBtn")
        await page.wait_for_load_state("networkidle")
        print("✅ 已登入")
        
        # 開啟排班頁面
        print("\n📄 開啟排班頁面...")
        await page.goto(PAGE_URL)
        await page.wait_for_load_state("networkidle")
        print("✅ 頁面已載入")
        
        print("\n" + "="*70)
        print("✅ 瀏覽器已開啟並登入！")
        print("="*70)
        print("\n請手動操作：")
        print("  1. 📅 排班年月：改為 2026/02")
        print("  2. 📆 工時制度區間：選擇 2026/02/12~2026/03/11")
        print("  3. 👥 排班方式：點選「群組」")
        print("  4. 📁 排班群組：選擇「2 - 兒家-保育股」")
        print("  5. ➕ 點擊「加入」")
        print("  6. 🗑️  班别選擇「取消」")
        print("  7. 🖱️  點擊要取消的日期格子（或全選）")
        print("  8. 💾 點擊「存檔」")
        print("\n瀏覽器會保持開啟，完成後請關閉視窗")
        print("="*70)
        
        # 保持開啟
        await asyncio.sleep(3600)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
