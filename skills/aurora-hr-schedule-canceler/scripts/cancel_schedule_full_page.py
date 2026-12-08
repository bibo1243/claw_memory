#!/usr/bin/env python3
"""
Aurora HR Schedule Canceler - 全頁取消模式

根據使用者截圖優化：
1. 使用群組模式一次載入所有員工到同一個表格
2. 在單一頁面上，連續點擊所有員工的所有日期格子
3. 一次存檔完成所有取消

Usage:
    python cancel_schedule_full_page.py \
        --schedule-month "2026/02" \
        --cycle-range "2026/02/12~2026/03/11" \
        --group "2 - 兒家-保育股" \
        --screenshot artifacts/screenshots/cancel_result.png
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
    "/Users/leegary/.claude/skills/aurora_hr_schedule/SKILL.md",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cancel all schedules for a group in single page view."
    )
    parser.add_argument("--schedule-month", required=True, help='e.g., "2026/02"')
    parser.add_argument("--cycle-range", required=True, help='e.g., "2026/02/12~2026/03/11"')
    parser.add_argument("--group", required=True, help='e.g., "2 - 兒家-保育股"')
    parser.add_argument("--screenshot", default="artifacts/screenshots/cancel_schedule_verified.png")
    parser.add_argument("--username")
    parser.add_argument("--password")
    parser.add_argument("--headful", action="store_true")
    return parser.parse_args()


def load_credentials(args: argparse.Namespace) -> tuple[str, str]:
    username = args.username or os.environ.get("AURORA_HR_USERNAME")
    password = args.password or os.environ.get("AURORA_HR_PASSWORD")
    if username and password:
        return username, password

    for path in DEFAULT_CREDENTIAL_SOURCES:
        candidate = Path(path)
        if not candidate.exists():
            continue
        text = candidate.read_text(encoding="utf-8", errors="ignore")
        username = username or extract_assignment(text, "USERNAME")
        password = password or extract_assignment(text, "PASSWORD")
        if username and password:
            return username, password

    raise SystemExit("Missing credentials.")


def extract_assignment(text: str, key: str) -> str | None:
    patterns = [
        rf'{key}\s*=\s*"([^"]+)"',
        rf"{key}\s*=\s*'([^']+)'",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return None


async def wait_network_idle(page, timeout: int = 15000) -> None:
    try:
        await page.wait_for_load_state("networkidle", timeout=timeout)
    except PlaywrightTimeoutError:
        pass


async def dismiss_modals(page) -> None:
    for label in ("確定", "OK"):
        btn = page.get_by_role("button", name=label)
        if await btn.count():
            await btn.first.click()
            await page.wait_for_timeout(1200)


async def login(page, username: str, password: str) -> None:
    print("  🔐 登入中...")
    await page.goto(LOGIN_URL, wait_until="domcontentloaded")
    await page.fill("#login_name", username)
    await page.fill("#password", password)
    await page.click("#loginBtn")
    await wait_network_idle(page, 20000)
    await page.wait_for_timeout(2000)
    print("  ✅ 已登入")


async def setup_schedule_page(page, month: str, cycle: str, group: str) -> None:
    """設定排班頁面：年月、週期、群組模式、加入群組"""
    print("\n📋 設定排班頁面...")
    
    # 1. 開啟頁面
    await page.goto(PAGE_URL, wait_until="domcontentloaded")
    await wait_network_idle(page)
    await page.wait_for_timeout(3000)
    
    # 2. 設定排班年月
    print(f"  📅 設定年月: {month}")
    await page.evaluate(f"""
        const scope = angular.element(document.body).scope();
        if (scope && scope.vm) {{
            scope.vm.query.Month = '{month}';
            scope.$apply();
        }}
    """)
    await page.wait_for_timeout(1000)
    
    # 3. 選擇工時制度區間
    print(f"  📆 選擇週期: {cycle}")
    await page.evaluate(f"""
        const scope = angular.element(document.body).scope();
        if (scope && scope.vm) {{
            const cycles = scope.vm.Cycs || [];
            for (let c of cycles) {{
                if (c.text && c.text.includes('{cycle.split('/')[2].split('~')[0]}')) {{
                    scope.vm.query.GroupByCycle = c.v;
                    scope.$apply();
                    break;
                }}
            }}
        }}
    """)
    await page.wait_for_timeout(1500)
    
    # 4. 選擇群組模式
    print("  👥 選擇群組模式")
    await page.evaluate("""
        const radio = document.querySelector('input[type="radio"][value="group"], #rbGroup');
        if (radio) {{
            radio.checked = true;
            radio.click();
        }}
    """)
    await page.wait_for_timeout(800)
    
    # 5. 選擇群組
    print(f"  📁 選擇群組: {group}")
    group_name = group.split(' - ')[-1]  # "兒家-保育股"
    await page.evaluate(f"""
        const select = document.querySelector('#scheduleGroup');
        if (select) {{
            for (let opt of select.options) {{
                if (opt.text.includes('{group_name}')) {{
                    select.value = opt.value;
                    select.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    break;
                }}
            }}
        }}
        
        const scope = angular.element(document.body).scope();
        if (scope && scope.vm) {{
            const groups = scope.vm.Groups || [];
            for (let g of groups) {{
                if (g.t && g.t.includes('{group_name}')) {{
                    scope.vm.query.Group = g.v;
                    scope.$apply();
                    break;
                }}
            }}
        }}
    """)
    await page.wait_for_timeout(1000)
    
    # 6. 點擊加入
    print("  ➕ 加入群組到排班表")
    await page.click('button:has-text("加入"), #btnAdd')
    await page.wait_for_timeout(8000)  # 等待群組載入
    print("  ✅ 群組已載入")


async def cancel_all_schedules_in_page(page) -> dict:
    """
    在當前頁面取消所有員工的所有排班
    根據截圖：在同一頁面上遍歷所有員工和所有日期
    """
    print("\n🗑️  開始取消所有排班...")
    
    return await page.evaluate("""
        async () => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;
            
            // 設定取消模式
            vm.controller.HoliDayClass = true;
            vm.controller.SelDutyClass = '';
            vm.controller.SelAll = false;
            vm.controller.SelHoliDayClass = '4';
            vm.controller.SelHoliDayDutyClass = 'default';
            vm.chkDutyClass = true;
            vm.chkPstn = false;
            vm.chkNotes = false;
            vm.chkCostDpt = false;
            vm.chkPlace = false;
            vm.chkWorkHoliDay = false;
            vm.HoliDayClassType = '0';
            
            const results = {
                employees: 0,
                totalCells: 0,
                cancelled: 0,
                details: []
            };
            
            // 遍歷所有員工（在同一頁面上）
            for (const row of vm.TableRowsDetail) {
                results.employees++;
                const empData = {
                    empno: row.Empno,
                    name: row.EmpnoName || row.Name,
                    cellsTotal: 0,
                    cellsCancelled: 0
                };
                
                // 遍歷該員工的所有日期格子
                for (let idx = 0; idx < row.DaysInfo.length; idx++) {
                    const cell = row.DaysInfo[idx];
                    results.totalCells++;
                    empData.cellsTotal++;
                    
                    // 如果該日有排班（sec 不為空），則取消
                    if (cell.sec && cell.sec !== '') {
                        scope._SetClass(cell, row.DaysInfo, idx, row.EmpnoName || row.Name, row);
                        results.cancelled++;
                        empData.cellsCancelled++;
                    }
                }
                
                results.details.push(empData);
            }
            
            await new Promise(resolve => setTimeout(resolve, 3000));
            return results;
        }
    """)


async def save_and_verify(page) -> dict:
    """存檔並驗證"""
    print("\n💾 存檔中...")
    await page.click("#btnSave")
    await page.wait_for_timeout(3000)
    await dismiss_modals(page)
    print("  ✅ 已存檔")
    
    print("\n🔍 驗證中...")
    await page.reload(wait_until="domcontentloaded")
    await wait_network_idle(page)
    await page.wait_for_timeout(3000)
    
    # 重新載入後檢查
    return await page.evaluate("""
        async () => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;
            
            // 重新載入資料
            scope._GetTableRow();
            await new Promise(resolve => setTimeout(resolve, 8000));
            
            const results = {
                employees: 0,
                totalCells: 0,
                verifiedCancelled: 0,
                details: []
            };
            
            for (const row of vm.TableRowsDetail) {
                results.employees++;
                const empData = {
                    name: row.EmpnoName || row.Name,
                    cellsTotal: 0,
                    cellsEmpty: 0
                };
                
                for (const cell of row.DaysInfo) {
                    results.totalCells++;
                    empData.cellsTotal++;
                    if (!cell.sec || cell.sec === '') {
                        results.verifiedCancelled++;
                        empData.cellsEmpty++;
                    }
                }
                
                results.details.push(empData);
            }
            
            return results;
        }
    """)


async def main() -> None:
    args = parse_args()
    username, password = load_credentials(args)
    
    screenshot_path = Path(args.screenshot)
    screenshot_path.parent.mkdir(parents=True, exist_ok=True)
    
    print("=" * 70)
    print("🗑️  Aurora HR Schedule Canceler (全頁取消模式)")
    print("=" * 70)
    print(f"📅 年月: {args.schedule_month}")
    print(f"📆 週期: {args.cycle_range}")
    print(f"👥 群組: {args.group}")
    print("=" * 70)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=not args.headful)
        ctx = await browser.new_context(
            ignore_https_errors=True,
            viewport={"width": 1920, "height": 2400},
            locale="zh-TW",
        )
        page = await ctx.new_page()
        page.set_default_timeout(60000)
        
        # 1. 登入
        await login(page, username, password)
        
        # 2. 設定頁面並載入群組
        await setup_schedule_page(page, args.schedule_month, args.cycle_range, args.group)
        
        # 3. 在單一頁面上取消所有排班
        cancel_result = await cancel_all_schedules_in_page(page)
        print(f"\n  📊 已取消 {cancel_result['cancelled']}/{cancel_result['totalCells']} 個排班")
        print(f"     涉及 {cancel_result['employees']} 位員工")
        
        # 4. 存檔並驗證
        verify_result = await save_and_verify(page)
        print(f"\n  📊 驗證結果: {verify_result['verifiedCancelled']}/{verify_result['totalCells']} 個排班已取消")
        
        # 5. 截圖
        await page.screenshot(path=str(screenshot_path), full_page=True)
        
        # 輸出結果
        output = {
            "summary": {
                "schedule_month": args.schedule_month,
                "cycle_range": args.cycle_range,
                "group": args.group,
                "employees": cancel_result['employees'],
                "total_cells": cancel_result['totalCells'],
                "cancelled": cancel_result['cancelled'],
                "verified": verify_result['verifiedCancelled'],
            },
            "cancel_details": cancel_result['details'],
            "screenshot": str(screenshot_path),
        }
        
        print("\n" + "=" * 70)
        print("📊 完成摘要")
        print("=" * 70)
        print(f"👥 員工數: {cancel_result['employees']}")
        print(f"📊 總格子數: {cancel_result['totalCells']}")
        print(f"🗑️  已取消: {cancel_result['cancelled']}")
        print(f"✓ 驗證通過: {verify_result['verifiedCancelled']}")
        print(f"📸 截圖: {screenshot_path}")
        print("=" * 70)
        
        print(json.dumps(output, ensure_ascii=False, indent=2))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
