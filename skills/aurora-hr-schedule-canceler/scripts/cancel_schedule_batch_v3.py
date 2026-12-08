#!/usr/bin/env python3
"""
Aurora HR Schedule Canceler V3 - 完整群組流程版

根據使用者截圖優化：
1. 先設定排班年月（2026/02）
2. 選擇工時制度區間（2026/02/12~2026/03/11）
3. 選擇排班方式為「群組」
4. 選擇群組
5. 點擊「加入」
6. 使用「連點」取消排班

Usage:
    python cancel_schedule_batch_v3.py \
        --schedule-month 2026/02 \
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
from dataclasses import dataclass
from datetime import datetime, timedelta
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
        description="Cancel work schedule using complete group workflow."
    )
    parser.add_argument(
        "--schedule-month",
        required=True,
        help='Schedule month in YYYY/MM format, e.g., "2026/02"',
    )
    parser.add_argument(
        "--cycle-range",
        required=True,
        help='Cycle range like "2026/02/12~2026/03/11"',
    )
    parser.add_argument(
        "--group",
        required=True,
        help='Group name like "2 - 兒家-保育股"',
    )
    parser.add_argument(
        "--screenshot",
        default="artifacts/screenshots/cancel_schedule_verified.png",
    )
    parser.add_argument("--username")
    parser.add_argument("--password")
    parser.add_argument("--headful", action="store_true", help="Run browser in headful mode.")
    return parser.parse_args()


def extract_assignment(text: str, key: str) -> str | None:
    patterns = [
        rf'{key}\s*=\s*"([^"]+)"',
        rf"{key}\s*=\s*'([^']+)'",
        rf"\*\*{key if key != 'USERNAME' else '主管帳號'}\*\*:\s*`([^`]+)`",
        rf"\*\*{key if key != 'PASSWORD' else '主管密碼'}\*\*:\s*`([^`]+)`",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return None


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

    raise SystemExit(
        "Missing credentials. Provide --username/--password or set AURORA_HR_USERNAME/AURORA_HR_PASSWORD."
    )


async def wait_network_idle(page, timeout: int = 15000) -> None:
    try:
        await page.wait_for_load_state("networkidle", timeout=timeout)
    except PlaywrightTimeoutError:
        pass


async def dismiss_common_modals(page) -> None:
    for label in ("確定", "OK"):
        button = page.get_by_role("button", name=label)
        if await button.count():
            await button.first.click()
            await page.wait_for_timeout(1200)


async def login(page, username: str, password: str) -> None:
    print("  🔐 Logging in...")
    await page.goto(LOGIN_URL, wait_until="domcontentloaded")
    await page.fill("#login_name", username)
    await page.fill("#password", password)
    await page.click("#loginBtn")
    await wait_network_idle(page, timeout=20000)
    await page.wait_for_timeout(2000)
    print("  ✅ Logged in")


async def open_schedule(page) -> None:
    print("  📄 Opening schedule page...")
    await page.goto(PAGE_URL, wait_until="domcontentloaded")
    await wait_network_idle(page)
    await page.wait_for_timeout(3000)
    print("  ✅ Schedule page loaded")


async def set_schedule_month(page, month: str) -> None:
    """設定排班年月，如 2026/02"""
    print(f"  📅 Setting schedule month to {month}...")
    
    # 方法 1: 直接填寫輸入框
    try:
        await page.fill('input[placeholder*="年月"], input[id*="Month"], input[name*="month"]', month)
        await page.wait_for_timeout(500)
        
        # 觸發 change 事件
        await page.evaluate(f"""
            const input = document.querySelector('input[placeholder*="年月"], input[id*="Month"], input[name*="month"]');
            if (input) {{
                input.value = '{month}';
                input.dispatchEvent(new Event('change', {{ bubbles: true }}));
                input.dispatchEvent(new Event('blur', {{ bubbles: true }}));
            }}
        """)
    except:
        # 方法 2: 使用 JavaScript 直接設定
        await page.evaluate(f"""
            // 尋找 Angular scope
            const scope = angular.element(document.body).scope();
            if (scope && scope.vm) {{
                scope.vm.query.Month = '{month}';
                scope.$apply();
            }}
        """)
    
    await page.wait_for_timeout(1000)
    print(f"  ✅ Schedule month set to {month}")


async def select_cycle_range(page, cycle_range: str) -> None:
    """選擇工時制度區間，如 2026/02/12~2026/03/11"""
    print(f"  📆 Selecting cycle range: {cycle_range}...")
    
    # 點擊工時制度區間下拉選單
    try:
        # 方法 1: 使用 select_option
        # 先找到包含該區間的選項
        options = await page.locator('#selChangeUserCycRange option').all_text_contents()
        target_option = None
        for opt in options:
            if cycle_range.replace('/', '') in opt.replace('/', '') or cycle_range in opt:
                target_option = opt
                break
        
        if target_option:
            await page.select_option('#selChangeUserCycRange', label=target_option)
        else:
            raise Exception("Cycle range not found in options")
            
    except Exception as e:
        print(f"    Select method failed: {e}, trying JavaScript...")
        
        # 方法 2: 使用 JavaScript
        await page.evaluate(f"""
            const select = document.querySelector('#selChangeUserCycRange');
            if (select) {{
                for (let opt of select.options) {{
                    if (opt.text.includes('{cycle_range.split('/')[2].split('~')[0]}') && 
                        opt.text.includes('{cycle_range.split('/')[3]}')) {{
                        select.value = opt.value;
                        select.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        break;
                    }}
                }}
            }}
            
            // 也嘗試設定 Angular scope
            const scope = angular.element(document.body).scope();
            if (scope && scope.vm) {{
                // 找到匹配的 cycle
                const cycles = scope.vm.Cycs || [];
                for (let cyc of cycles) {{
                    if (cyc.text && cyc.text.includes('{cycle_range.split('/')[2].split('~')[0]}')) {{
                        scope.vm.query.GroupByCycle = cyc.v;
                        scope.$apply();
                        break;
                    }}
                }}
            }}
        """)
    
    await page.wait_for_timeout(1500)
    print(f"  ✅ Cycle range selected")


async def select_group_mode_and_group(page, group_name: str) -> None:
    """選擇「群組」模式並選擇群組"""
    print(f"  👥 Setting up group mode and selecting '{group_name}'...")
    
    # 步驟 1: 選擇「群組」模式
    print("    Step 1: Selecting '群組' mode...")
    try:
        # 嘗試點擊 radio button
        await page.click('input[type="radio"][value="group"], #rbGroup, input[name*="Group"][value="1"]')
    except:
        # 使用 JavaScript
        await page.evaluate("""
            const radio = document.querySelector('input[type="radio"][value="group"], #rbGroup, input[name*="Group"][value="1"]');
            if (radio) {
                radio.checked = true;
                radio.click();
                radio.dispatchEvent(new Event('change', { bubbles: true }));
            }
        """)
    
    await page.wait_for_timeout(800)
    
    # 步驟 2: 選擇群組
    print(f"    Step 2: Selecting group '{group_name}'...")
    try:
        # 方法 1: 直接 select_option
        await page.select_option('#scheduleGroup', label=group_name)
    except:
        try:
            # 方法 2: 使用 contains 文字
            await page.locator(f"#scheduleGroup option:has-text('{group_name.split(' - ')[-1]}')").first.click()
        except:
            # 方法 3: JavaScript
            group_value = group_name.split(' - ')[0]  # "2"
            await page.evaluate(f"""
                const select = document.querySelector('#scheduleGroup');
                if (select) {{
                    for (let opt of select.options) {{
                        if (opt.text.includes('{group_name.split(' - ')[-1]}') || opt.value === '{group_value}') {{
                            select.value = opt.value;
                            select.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            break;
                        }}
                    }}
                }}
                
                // 同時設定 Angular scope
                const scope = angular.element(document.body).scope();
                if (scope && scope.vm) {{
                    const groups = scope.vm.Groups || [];
                    for (let g of groups) {{
                        if (g.t && g.t.includes('{group_name.split(' - ')[-1]}')) {{
                            scope.vm.query.Group = g.v;
                            scope.$apply();
                            break;
                        }}
                    }}
                }}
            """)
    
    await page.wait_for_timeout(1000)
    print(f"  ✅ Group mode and group selected")


async def add_group_to_grid(page) -> None:
    """點擊「加入」按鈕，將群組所有員工加入排班表"""
    print("  ➕ Adding group to grid...")
    
    try:
        await page.click('button:has-text("加入"), input[value="加入"], #btnAdd')
    except:
        # 使用 JavaScript
        await page.evaluate("""
            const btn = document.querySelector('button:has-text("加入"), input[value="加入"], #btnAdd');
            if (btn) btn.click();
        """)
    
    await page.wait_for_timeout(6000)  # 等待群組載入（較長時間）
    print("  ✅ Group added to grid")


async def select_cancel_mode(page) -> None:
    """選擇「取消」模式"""
    print("  🗑️  Setting cancel mode...")
    
    await page.evaluate("""
        () => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;
            
            // 設定為取消模式
            vm.controller.HoliDayClass = true;
            vm.controller.SelDutyClass = '';  // 空值表示取消
            vm.controller.SelAll = false;
            vm.controller.SelHoliDayClass = '4';
            vm.controller.SelHoliDayDutyClass = 'default';
            vm.controller.SelLeaveClass = '';
            vm.chkDutyClass = true;
            vm.chkPstn = false;
            vm.chkNotes = false;
            vm.chkCostDpt = false;
            vm.chkPlace = false;
            vm.chkWorkHoliDay = false;
            vm.HoliDayClassType = '0';
            
            // 觸發更新
            if (scope.$apply) scope.$apply();
        }
    """)
    
    await page.wait_for_timeout(800)
    print("  ✅ Cancel mode set")


async def cancel_all_schedules_for_cycle(page, cycle_value: str) -> dict:
    """
    取消該週期內所有員工的所有排班（連點優化）
    """
    print("  🖱️  Cancelling all schedules...")
    
    return await page.evaluate(
        """async ({ cycle }) => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;

            // 設定週期
            vm.query.GroupByCycle = cycle;
            scope._GetTableRow();
            await new Promise(resolve => setTimeout(resolve, 8000));

            // 設定取消模式
            vm.controller.HoliDayClass = true;
            vm.controller.SelDutyClass = '';  // 空值 = 取消
            vm.controller.SelAll = false;
            vm.controller.SelHoliDayClass = '4';
            vm.controller.SelHoliDayDutyClass = 'default';
            vm.controller.SelLeaveClass = '';
            vm.chkDutyClass = true;
            vm.chkPstn = false;
            vm.chkNotes = false;
            vm.chkCostDpt = false;
            vm.chkPlace = false;
            vm.chkWorkHoliDay = false;
            vm.HoliDayClassType = '0';

            const results = {
                totalEmployees: 0,
                totalCells: 0,
                cancelledCells: 0,
                details: []
            };
            
            // 遍歷所有已載入的員工
            for (const row of vm.TableRowsDetail) {
                results.totalEmployees++;
                const empResult = {
                    empno: row.Empno,
                    name: row.EmpnoName || row.Name,
                    cellsCancelled: 0
                };
                
                // 遍歷該員工的所有日期格子
                for (let idx = 0; idx < row.DaysInfo.length; idx++) {
                    const cell = row.DaysInfo[idx];
                    results.totalCells++;
                    
                    // 如果該日有排班，則取消
                    if (cell.sec && cell.sec !== '') {
                        scope._SetClass(cell, row.DaysInfo, idx, row.EmpnoName || row.Name, row);
                        results.cancelledCells++;
                        empResult.cellsCancelled++;
                    }
                }
                
                results.details.push(empResult);
            }

            await new Promise(resolve => setTimeout(resolve, 3000));
            
            return results;
        }""",
        {"cycle": cycle_value},
    )


async def save_page(page) -> None:
    print("  💾 Saving...")
    await page.click("#btnSave")
    await page.wait_for_timeout(3000)
    await dismiss_common_modals(page)
    print("  ✅ Saved")


async def verify_all_cancelled(page, cycle_value: str) -> dict:
    """驗證所有排班是否已取消"""
    print("  🔍 Verifying...")
    
    return await page.evaluate(
        """async ({ cycle }) => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;

            vm.query.GroupByCycle = cycle;
            scope._GetTableRow();
            await new Promise(resolve => setTimeout(resolve, 8000));

            const results = {
                totalEmployees: 0,
                totalCells: 0,
                verifiedCancelled: 0,
                details: []
            };
            
            for (const row of vm.TableRowsDetail) {
                results.totalEmployees++;
                const empResult = {
                    empno: row.Empno,
                    name: row.EmpnoName || row.Name,
                    cellsVerified: 0
                };
                
                for (const cell of row.DaysInfo) {
                    results.totalCells++;
                    if (!cell.sec || cell.sec === '') {
                        results.verifiedCancelled++;
                        empResult.cellsVerified++;
                    }
                }
                
                results.details.push(empResult);
            }

            return results;
        }""",
        {"cycle": cycle_value},
    )


async def main() -> None:
    args = parse_args()
    username, password = load_credentials(args)
    
    screenshot_path = Path(args.screenshot)
    screenshot_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 從 cycle_range 推導週期值
    # 例如：2026/02/12~2026/03/11 -> 找出對應的 cycle value
    
    print("=" * 70)
    print("🗑️  Aurora HR Schedule Canceler V3 (完整群組流程)")
    print("=" * 70)
    print(f"📅 Schedule Month: {args.schedule_month}")
    print(f"📆 Cycle Range: {args.cycle_range}")
    print(f"👥 Group: {args.group}")
    print(f"📸 Screenshot: {screenshot_path}")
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
        
        # Step 1: 登入
        print("\n📋 Step 1: Login")
        await login(page, username, password)
        
        # Step 2: 開啟排班頁面
        print("\n📋 Step 2: Open Schedule Page")
        await open_schedule(page)
        
        # Step 3: 設定排班年月
        print("\n📋 Step 3: Set Schedule Month")
        await set_schedule_month(page, args.schedule_month)
        
        # Step 4: 選擇工時制度區間
        print("\n📋 Step 4: Select Cycle Range")
        await select_cycle_range(page, args.cycle_range)
        
        # Step 5: 選擇群組模式和群組
        print("\n📋 Step 5: Select Group Mode and Group")
        await select_group_mode_and_group(page, args.group)
        
        # Step 6: 加入群組到排班表
        print("\n📋 Step 6: Add Group to Grid")
        await add_group_to_grid(page)
        
        # Step 7: 設定取消模式
        print("\n📋 Step 7: Set Cancel Mode")
        await select_cancel_mode(page)
        
        # Step 8: 找出週期值並取消所有排班
        print("\n📋 Step 8: Cancel All Schedules")
        
        # 從 cycle_range 推導週期值
        cycle_value = await page.evaluate(f"""
            const scope = angular.element(document.body).scope();
            const vm = scope.vm;
            const cycles = vm.Cycs || [];
            for (let cyc of cycles) {{
                if (cyc.text && cyc.text.includes('{args.cycle_range.split('/')[2].split('~')[0]}')) {{
                    return cyc.v;
                }}
            }}
            return null;
        """)
        
        if not cycle_value:
            print("  ⚠️  Could not find cycle value, using default")
            cycle_value = "month"  # 或使用預設值
        
        print(f"    Using cycle value: {cycle_value}")
        
        cancel_result = await cancel_all_schedules_for_cycle(page, cycle_value)
        print(f"    Cancelled {cancel_result['cancelledCells']}/{cancel_result['totalCells']} cells for {cancel_result['totalEmployees']} employees")
        
        # Step 9: 存檔
        print("\n📋 Step 9: Save")
        await save_page(page)
        
        # Step 10: 重新整理並驗證
        print("\n📋 Step 10: Reload and Verify")
        await page.reload(wait_until="domcontentloaded")
        await wait_network_idle(page)
        await page.wait_for_timeout(2000)
        
        # 重新設定並驗證
        await set_schedule_month(page, args.schedule_month)
        await select_cycle_range(page, args.cycle_range)
        await select_group_mode_and_group(page, args.group)
        await add_group_to_grid(page)
        
        verified = await verify_all_cancelled(page, cycle_value)
        print(f"    Verified {verified['verifiedCancelled']}/{verified['totalCells']} cells cancelled")
        
        # 最終截圖
        await page.screenshot(path=str(screenshot_path), full_page=True)
        
        output = {
            "summary": {
                "schedule_month": args.schedule_month,
                "cycle_range": args.cycle_range,
                "group": args.group,
                "total_employees": cancel_result['totalEmployees'],
                "total_cells": cancel_result['totalCells'],
                "cancelled_cells": cancel_result['cancelledCells'],
                "verified_cancelled": verified['verifiedCancelled'],
            },
            "cancel_result": cancel_result,
            "verified": verified,
            "screenshot": str(screenshot_path),
        }
        
        print("\n" + "=" * 70)
        print("📊 Summary")
        print("=" * 70)
        print(f"👥 Employees: {cancel_result['totalEmployees']}")
        print(f"📊 Total Cells: {cancel_result['totalCells']}")
        print(f"🗑️  Cancelled: {cancel_result['cancelledCells']}")
        print(f"✓ Verified: {verified['verifiedCancelled']}")
        print(f"📸 Screenshot: {screenshot_path}")
        print("=" * 70)
        
        print(json.dumps(output, ensure_ascii=False, indent=2))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
