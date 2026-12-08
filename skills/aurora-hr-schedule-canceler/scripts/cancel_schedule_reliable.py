#!/usr/bin/env python3
"""
Aurora HR Schedule Canceler - 可靠操作版本

使用 Playwright 原生操作，確保正確觸發 Angular 頁面更新
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
from pathlib import Path

from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright

LOGIN_URL = "https://ih5667-login.aoacloud.com.tw/Home/DeskAuthIndex"
PAGE_URL = "https://erp3.aoacloud.com.tw/HR/HRHB007S00.aspx"

DEFAULT_CREDENTIAL_SOURCES = [
    "/Users/leegary/小程序/elearning_scraper/scripts/inspection/inspect_schedule_page.py",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--schedule-month", required=True)
    parser.add_argument("--cycle-range", required=True)
    parser.add_argument("--group", required=True)
    parser.add_argument("--screenshot", default="artifacts/screenshots/cancel_result.png")
    parser.add_argument("--username")
    parser.add_argument("--password")
    parser.add_argument("--headful", action="store_true")
    return parser.parse_args()


def load_credentials(args: argparse.Namespace) -> tuple[str, str]:
    username = args.username or os.environ.get("AURORA_HR_USERNAME")
    password = args.password or os.environ.get("AURORA_HR_PASSWORD")
    if username and password:
        return username, password
    raise SystemExit("Missing credentials.")


async def login(page, username: str, password: str) -> None:
    print("  🔐 登入中...")
    await page.goto(LOGIN_URL, wait_until="domcontentloaded")
    await page.fill("#login_name", username)
    await page.fill("#password", password)
    await page.click("#loginBtn")
    await page.wait_for_load_state("networkidle", timeout=30000)
    await page.wait_for_timeout(3000)
    print("  ✅ 已登入")


async def setup_page(page, month: str, cycle: str, group: str) -> None:
    """使用原生 Playwright 操作設定頁面"""
    print("\n📋 設定排班頁面...")
    
    # 1. 開啟頁面
    await page.goto(PAGE_URL, wait_until="domcontentloaded")
    await page.wait_for_load_state("networkidle", timeout=30000)
    await page.wait_for_timeout(5000)  # 等待 Angular 完全載入
    
    # 截圖檢查初始狀態
    await page.screenshot(path="artifacts/screenshots/step1_initial.png")
    print("  📸 已截圖: step1_initial.png")
    
    # 2. 設定排班年月 - 點擊輸入框並填寫
    print(f"  📅 設定年月: {month}")
    month_input = page.locator('input[placeholder*="年月"], input[id*="Month"]').first
    await month_input.click()
    await month_input.fill("")
    await month_input.fill(month)
    await month_input.press("Tab")  # 觸發 blur 事件
    await page.wait_for_timeout(2000)
    
    # 3. 選擇工時制度區間
    print(f"  📆 選擇週期...")
    cycle_select = page.locator('#selChangeUserCycRange').first
    await cycle_select.click()
    await page.wait_for_timeout(500)
    
    # 尋找包含目標日期的選項
    options = await cycle_select.locator('option').all_text_contents()
    target_option = None
    for opt in options:
        if '2026/02/12' in opt or '02/12' in opt:
            target_option = opt.strip()
            break
    
    if target_option:
        await cycle_select.select_option(label=target_option)
        print(f"     選擇: {target_option}")
    else:
        # 嘗試直接選擇包含 2/12 的選項
        await cycle_select.select_option(index=3)  # 通常是第4個選項
    
    await page.wait_for_timeout(2000)
    await page.screenshot(path="artifacts/screenshots/step2_cycle_selected.png")
    
    # 4. 選擇群組模式 - 點擊 radio button
    print("  👥 選擇群組模式")
    group_radio = page.locator('input[type="radio"][value="group"]').first
    await group_radio.click(force=True)
    await page.wait_for_timeout(2000)
    
    await page.screenshot(path="artifacts/screenshots/step3_group_mode.png")
    
    # 5. 選擇群組
    print(f"  📁 選擇群組: {group}")
    group_select = page.locator('#scheduleGroup').first
    await group_select.click()
    await page.wait_for_timeout(500)
    
    # 選擇「兒家-保育股」
    group_options = await group_select.locator('option').all_text_contents()
    for i, opt in enumerate(group_options):
        if '兒家-保育股' in opt or '保育股' in opt:
            await group_select.select_option(index=i)
            print(f"     選擇: {opt.strip()}")
            break
    
    await page.wait_for_timeout(2000)
    await page.screenshot(path="artifacts/screenshots/step4_group_selected.png")
    
    # 6. 點擊加入
    print("  ➕ 加入群組")
    add_button = page.locator('button:has-text("加入"), input[value="加入"]').first
    await add_button.click()
    await page.wait_for_timeout(10000)  # 等待群組載入
    
    await page.screenshot(path="artifacts/screenshots/step5_group_added.png")
    print("  ✅ 群組已載入")


async def cancel_all_schedules(page) -> dict:
    """取消所有排班"""
    print("\n🗑️  開始取消排班...")
    
    return await page.evaluate("""
        async () => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;
            
            // 設定取消模式
            vm.controller.HoliDayClass = true;
            vm.controller.SelDutyClass = '';
            vm.chkDutyClass = true;
            
            const results = { employees: 0, totalCells: 0, cancelled: 0 };
            
            for (const row of vm.TableRowsDetail) {
                results.employees++;
                for (let idx = 0; idx < row.DaysInfo.length; idx++) {
                    const cell = row.DaysInfo[idx];
                    results.totalCells++;
                    if (cell.sec && cell.sec !== '') {
                        scope._SetClass(cell, row.DaysInfo, idx, row.EmpnoName || row.Name, row);
                        results.cancelled++;
                    }
                }
            }
            
            await new Promise(r => setTimeout(r, 3000));
            return results;
        }
    """)


async def save_and_verify(page) -> dict:
    """存檔並驗證"""
    print("\n💾 存檔中...")
    await page.click("#btnSave")
    await page.wait_for_timeout(5000)
    
    # 處理彈窗
    for label in ("確定", "OK"):
        btn = page.get_by_role("button", name=label)
        if await btn.count():
            await btn.first.click()
            await page.wait_for_timeout(1500)
    
    print("  ✅ 已存檔")
    
    # 驗證
    print("\n🔍 驗證中...")
    await page.reload(wait_until="domcontentloaded")
    await page.wait_for_timeout(5000)
    
    return await page.evaluate("""
        async () => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;
            scope._GetTableRow();
            await new Promise(r => setTimeout(r, 8000));
            
            let verified = 0, total = 0;
            for (const row of vm.TableRowsDetail) {
                for (const cell of row.DaysInfo) {
                    total++;
                    if (!cell.sec || cell.sec === '') verified++;
                }
            }
            return { verified, total };
        }
    """)


async def main() -> None:
    args = parse_args()
    username, password = load_credentials(args)
    
    screenshot_path = Path(args.screenshot)
    screenshot_path.parent.mkdir(parents=True, exist_ok=True)
    
    print("=" * 70)
    print("🗑️  Aurora HR Schedule Canceler (可靠操作版本)")
    print("=" * 70)
    print(f"📅 年月: {args.schedule_month}")
    print(f"📆 週期: {args.cycle_range}")
    print(f"👥 群組: {args.group}")
    print("=" * 70)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=not args.headful,
            slow_mo=100  # 減慢操作以便觀察
        )
        ctx = await browser.new_context(
            ignore_https_errors=True,
            viewport={"width": 1920, "height": 2400},
            locale="zh-TW",
        )
        page = await ctx.new_page()
        page.set_default_timeout(60000)
        
        # 1. 登入
        await login(page, username, password)
        
        # 2. 設定頁面
        await setup_page(page, args.schedule_month, args.cycle_range, args.group)
        
        # 3. 取消排班
        cancel_result = await cancel_all_schedules(page)
        print(f"\n  📊 已取消 {cancel_result['cancelled']}/{cancel_result['totalCells']} 個排班")
        
        # 4. 存檔驗證
        verify_result = await save_and_verify(page)
        print(f"\n  📊 驗證: {verify_result['verified']}/{verify_result['total']} 已取消")
        
        # 5. 最終截圖
        await page.screenshot(path=str(screenshot_path), full_page=True)
        
        print("\n" + "=" * 70)
        print("📊 完成")
        print("=" * 70)
        print(f"🗑️  已取消: {cancel_result['cancelled']}")
        print(f"✓ 驗證: {verify_result['verified']}")
        print(f"📸 截圖: {screenshot_path}")
        print("=" * 70)
        
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
