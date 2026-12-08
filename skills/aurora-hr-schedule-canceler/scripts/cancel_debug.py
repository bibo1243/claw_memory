#!/usr/bin/env python3
import os
"""簡化除錯版本"""

import asyncio
from playwright.async_api import async_playwright

LOGIN_URL = "https://ih5667-login.aoacloud.com.tw/Home/DeskAuthIndex"
PAGE_URL = "https://erp3.aoacloud.com.tw/HR/HRHB007S00.aspx"

USERNAME = "bibo1243"
PASSWORD = os.environ.get("AURORA_HR_USER", "")

async def main():
    print("🚀 啟動瀏覽器...")
    
    async with async_playwright() as p:
        # 啟動瀏覽器（強制 headful）
        browser = await p.chromium.launch(
            headless=False,
            slow_mo=200
        )
        print("✅ 瀏覽器已啟動")
        
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="zh-TW"
        )
        page = await context.new_page()
        
        # 1. 登入
        print("\n🔐 登入中...")
        await page.goto(LOGIN_URL)
        await page.fill("#login_name", USERNAME)
        await page.fill("#password", PASSWORD)
        await page.click("#loginBtn")
        await page.wait_for_load_state("networkidle")
        await page.wait_for_timeout(3000)
        print("✅ 已登入")
        
        # 2. 開啟排班頁面
        print("\n📄 開啟排班頁面...")
        await page.goto(PAGE_URL)
        await page.wait_for_load_state("networkidle")
        await page.wait_for_timeout(5000)
        print("✅ 頁面已載入")
        
        # 截圖檢查
        await page.screenshot(path="artifacts/screenshots/debug_1_loaded.png", full_page=True)
        print("📸 已截圖: debug_1_loaded.png")
        
        # 3. 設定年月
        print("\n📅 設定年月為 2026/02...")
        month_inputs = await page.locator('input').all()
        for i, inp in enumerate(month_inputs):
            try:
                placeholder = await inp.get_attribute('placeholder') or ''
                if '年月' in placeholder or 'month' in placeholder.lower():
                    print(f"   找到年月輸入框 #{i}")
                    await inp.click()
                    await inp.fill("2026/02")
                    await inp.press("Tab")
                    await page.wait_for_timeout(2000)
                    break
            except:
                pass
        
        await page.screenshot(path="artifacts/screenshots/debug_2_month.png", full_page=True)
        print("📸 已截圖: debug_2_month.png")
        
        # 4. 選擇週期
        print("\n📆 選擇週期...")
        try:
            cycle_select = await page.wait_for_selector('#selChangeUserCycRange', timeout=10000)
            await cycle_select.click()
            await page.wait_for_timeout(1000)
            
            # 選擇第4個選項（通常是 2026/02/12~2026/03/11）
            options = await page.locator('#selChangeUserCycRange option').all()
            print(f"   找到 {len(options)} 個週期選項")
            for i, opt in enumerate(options):
                text = await opt.text_content()
                print(f"     {i}: {text}")
                if '02/12' in text or '2026/02/12' in text:
                    await cycle_select.select_option(index=i)
                    print(f"   選擇選項 {i}: {text}")
                    break
            
            await page.wait_for_timeout(2000)
        except Exception as e:
            print(f"   ⚠️ 選擇週期失敗: {e}")
        
        await page.screenshot(path="artifacts/screenshots/debug_3_cycle.png", full_page=True)
        print("📸 已截圖: debug_3_cycle.png")
        
        # 5. 選擇群組模式
        print("\n👥 選擇群組模式...")
        try:
            # 尋找群組 radio button
            radios = await page.locator('input[type="radio"]').all()
            for radio in radios:
                value = await radio.get_attribute('value') or ''
                name = await radio.get_attribute('name') or ''
                if value == 'group' or 'Group' in name:
                    print(f"   找到群組 radio button")
                    await radio.click()
                    await page.wait_for_timeout(2000)
                    break
        except Exception as e:
            print(f"   ⚠️ 選擇群組模式失敗: {e}")
        
        await page.screenshot(path="artifacts/screenshots/debug_4_group_mode.png", full_page=True)
        print("📸 已截圖: debug_4_group_mode.png")
        
        # 6. 選擇群組
        print("\n📁 選擇群組...")
        try:
            group_select = await page.wait_for_selector('#scheduleGroup', timeout=10000)
            await group_select.click()
            await page.wait_for_timeout(1000)
            
            options = await page.locator('#scheduleGroup option').all()
            print(f"   找到 {len(options)} 個群組選項")
            for i, opt in enumerate(options):
                text = await opt.text_content()
                if '兒家-保育股' in text or '保育股' in text:
                    await group_select.select_option(index=i)
                    print(f"   選擇: {text}")
                    break
            
            await page.wait_for_timeout(2000)
        except Exception as e:
            print(f"   ⚠️ 選擇群組失敗: {e}")
        
        await page.screenshot(path="artifacts/screenshots/debug_5_group.png", full_page=True)
        print("📸 已截圖: debug_5_group.png")
        
        # 7. 點擊加入
        print("\n➕ 點擊加入...")
        try:
            add_btn = await page.wait_for_selector('button:has-text("加入")', timeout=10000)
            await add_btn.click()
            print("   已點擊加入，等待載入...")
            await page.wait_for_timeout(10000)
        except Exception as e:
            print(f"   ⚠️ 點擊加入失敗: {e}")
        
        await page.screenshot(path="artifacts/screenshots/debug_6_added.png", full_page=True)
        print("📸 已截圖: debug_6_added.png")
        
        print("\n✅ 設定完成！")
        print("\n⏸️  瀏覽器保持開啟，請按 Ctrl+C 結束")
        
        # 保持瀏覽器開啟
        await asyncio.sleep(3600)
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
