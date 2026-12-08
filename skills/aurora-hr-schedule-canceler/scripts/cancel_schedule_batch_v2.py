#!/usr/bin/env python3
"""
Aurora HR Schedule Canceler V2 - 批次取消排班（優化版）

新特性：
1. 使用「群組」模式一次加入所有員工
2. 「連點」功能：一次點擊多個員工的同一日期
3. 逐日批次處理，一次存檔

Usage:
    python cancel_schedule_batch_v2.py \
        --start-date 20260212 \
        --end-date 20260311 \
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


@dataclass
class TargetEmployee:
    label: str
    empno: str
    name: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cancel work schedule using group mode with multi-click optimization."
    )
    parser.add_argument(
        "--start-date",
        required=True,
        help="Start date in YYYYMMDD format.",
    )
    parser.add_argument(
        "--end-date",
        required=True,
        help="End date in YYYYMMDD format.",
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


def normalize_ymd(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if len(digits) != 8:
        raise SystemExit(f"Invalid date: {value}")
    return digits


def get_date_range(start_ymd: str, end_ymd: str) -> list[str]:
    """Generate list of dates between start and end (inclusive)."""
    start = datetime.strptime(start_ymd, "%Y%m%d")
    end = datetime.strptime(end_ymd, "%Y%m%d")
    
    dates = []
    current = start
    while current <= end:
        dates.append(current.strftime("%Y%m%d"))
        current += timedelta(days=1)
    
    return dates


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
    await page.goto(LOGIN_URL, wait_until="domcontentloaded")
    await page.fill("#login_name", username)
    await page.fill("#password", password)
    await page.click("#loginBtn")
    await wait_network_idle(page, timeout=20000)
    await page.wait_for_timeout(2000)


async def open_schedule(page) -> None:
    await page.goto(PAGE_URL, wait_until="domcontentloaded")
    await wait_network_idle(page)
    await page.wait_for_timeout(3000)


async def select_group_mode(page) -> None:
    """選擇「群組」模式"""
    # 點擊「群組」radio button
    try:
        await page.click('input[type="radio"][value="group"], input[name="scheduleMode"][value="group"]')
    except:
        # 如果找不到，嘗試 JavaScript
        await page.evaluate("""
            const radio = document.querySelector('input[type="radio"][value="group"]');
            if (radio) radio.click();
        """)
    await page.wait_for_timeout(1000)


async def select_group(page, group_name: str) -> None:
    """選擇群組，如「2 - 兒家-保育股」"""
    # 嘗試多種方式選擇群組
    try:
        # 方法 1: 直接 select_option
        await page.select_option("#scheduleGroup", label=group_name)
    except:
        try:
            # 方法 2: 使用 contains 文字
            await page.locator(f"#scheduleGroup option:has-text('{group_name}')").first.click()
        except:
            # 方法 3: JavaScript
            await page.evaluate(f"""
                const select = document.querySelector('#scheduleGroup');
                if (select) {{
                    for (let opt of select.options) {{
                        if (opt.text.includes('{group_name.split(" - ")[-1]}')) {{
                            select.value = opt.value;
                            select.dispatchEvent(new Event('change'));
                            break;
                        }}
                    }}
                }}
            """)
    await page.wait_for_timeout(1500)


async def add_group_to_grid(page) -> None:
    """點擊「加入」按鈕，將群組所有員工加入排班表"""
    await page.click('button:has-text("加入"), input[value="加入"]')
    await page.wait_for_timeout(5000)  # 等待群組載入


def parse_cycle_text_range(text: str) -> tuple[datetime, datetime] | None:
    if text.startswith("-"):
        return None
    match = re.search(r"(\d{4}/\d{2}/\d{2})~(\d{4}/\d{2}/\d{2})", text)
    if not match:
        return None
    start = datetime.strptime(match.group(1), "%Y/%m/%d")
    end = datetime.strptime(match.group(2), "%Y/%m/%d")
    return start, end


async def infer_cycle(page, target_ymd: str) -> dict[str, str]:
    target_date = datetime.strptime(target_ymd, "%Y%m%d")
    payload = await page.locator("#divSearchEmployee #selChangeUserCycRange").evaluate(
        """(el) => Array.from(el.options).map(o => ({{
            value: String(o.value || '').replace(/^string:/, ''),
            text: o.text.trim()
        }}))"""
    )
    for option in payload:
        if option["value"] == "month":
            continue
        parsed = parse_cycle_text_range(option["text"])
        if not parsed:
            continue
        start, end = parsed
        if start <= target_date <= end:
            return option
    raise RuntimeError(f"No cycle matched {target_ymd}.")


async def select_cancel_mode(page) -> None:
    """選擇「取消」模式"""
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


async def cancel_date_for_all_employees(
    page, cycle: str, target_ymd: str
) -> dict[str, object]:
    """
    對所有已載入的員工，取消指定日期的排班（連點優化）
    
    根據截圖：可以在不同員工的紅框處連點，一次處理所有員工的同一日期
    """
    return await page.evaluate(
        """async ({ cycle, ymd }) => {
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

            const results = [];
            
            // 遍歷所有已載入的員工（連點優化）
            for (const row of vm.TableRowsDetail) {
                const idx = row.DaysInfo.findIndex(d => d.date === ymd);
                if (idx < 0) continue;

                const cell = row.DaysInfo[idx];
                const hadSchedule = cell.sec && cell.sec !== '';
                const beforeSec = cell.sec;
                const beforeShort = cell.NameShort;

                // 如果該日有排班，則取消
                if (hadSchedule) {
                    scope._SetClass(cell, row.DaysInfo, idx, row.EmpnoName || row.Name, row);
                }

                results.push({
                    empno: row.Empno,
                    name: row.EmpnoName || row.Name,
                    hadSchedule: hadSchedule,
                    before: { sec: beforeSec, short: beforeShort },
                    after: {
                        sec: cell.sec,
                        short: cell.NameShort,
                        isCancelled: !cell.sec || cell.sec === ''
                    }
                });
            }

            await new Promise(resolve => setTimeout(resolve, 2000));
            
            return {
                date: ymd,
                employeeCount: results.length,
                results: results
            };
        }""",
        {"cycle": cycle, "ymd": target_ymd},
    )


async def verify_cancelled_for_all(page, cycle: str, target_ymd: str) -> dict[str, object]:
    """驗證所有員工該日期的排班是否已取消"""
    return await page.evaluate(
        """async ({ cycle, ymd }) => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;

            vm.query.GroupByCycle = cycle;
            scope._GetTableRow();
            await new Promise(resolve => setTimeout(resolve, 8000));

            const results = [];
            
            for (const row of vm.TableRowsDetail) {
                const target = row.DaysInfo.find(d => d.date === ymd);
                if (!target) continue;

                results.push({
                    empno: row.Empno,
                    name: row.EmpnoName || row.Name,
                    target: {
                        date: target.date,
                        sec: target.sec,
                        short: target.NameShort,
                        isCancelled: !target.sec || target.sec === ''
                    }
                });
            }

            return {
                date: ymd,
                employeeCount: results.length,
                results: results
            };
        }""",
        {"cycle": cycle, "ymd": target_ymd},
    )


async def save_page(page) -> None:
    await page.click("#btnSave")
    await page.wait_for_timeout(3000)
    await dismiss_common_modals(page)


async def process_daily_batch(
    page,
    dates: list[str],
    group_name: str,
    screenshot_path: Path,
) -> list[dict]:
    """
    逐日批次處理：對每個日期，取消所有員工的排班
    使用「連點」優化：一次點擊所有員工的同一日期
    """
    results = []
    
    for target_ymd in dates:
        date_str = f"{target_ymd[:4]}-{target_ymd[4:6]}-{target_ymd[6:]}"
        print(f"\n📅 Processing date: {date_str}")
        
        # 推導週期
        cycle_info = await infer_cycle(page, target_ymd)
        cycle_code = cycle_info["value"]
        
        # 執行取消（連點優化：一次處理所有員工）
        print(f"  🖱️  Cancelling all employees for this date...", end=" ")
        try:
            cancel_result = await cancel_date_for_all_employees(page, cycle_code, target_ymd)
            cancelled_count = sum(1 for r in cancel_result["results"] if r["after"]["isCancelled"])
            print(f"✓ ({cancelled_count}/{cancel_result['employeeCount']} cancelled)")
        except Exception as e:
            print(f"✗ Error: {e}")
            results.append({
                "date": target_ymd,
                "error": str(e),
                "status": "error"
            })
            continue
        
        # 存檔
        print(f"  💾 Saving...", end=" ")
        await save_page(page)
        print("✓")
        
        # 重新整理並驗證
        print(f"  🔍 Verifying...", end=" ")
        await page.reload(wait_until="domcontentloaded")
        await wait_network_idle(page)
        await page.wait_for_timeout(2000)
        
        # 重新加入群組
        await select_group_mode(page)
        await select_group(page, group_name)
        await add_group_to_grid(page)
        
        # 驗證
        verified = await verify_cancelled_for_all(page, cycle_code, target_ymd)
        verified_count = sum(1 for r in verified["results"] if r["target"]["isCancelled"])
        print(f"✓ ({verified_count}/{verified['employeeCount']} verified)")
        
        results.append({
            "date": target_ymd,
            "cycle": cycle_info,
            "cancel_result": cancel_result,
            "verified": verified,
            "status": "completed"
        })
    
    return results


async def main() -> None:
    args = parse_args()
    username, password = load_credentials(args)
    
    start_ymd = normalize_ymd(args.start_date)
    end_ymd = normalize_ymd(args.end_date)
    dates = get_date_range(start_ymd, end_ymd)
    
    screenshot_path = Path(args.screenshot)
    screenshot_path.parent.mkdir(parents=True, exist_ok=True)
    
    print("=" * 70)
    print("🗑️  Aurora HR Schedule Canceler V2 (連點優化版)")
    print("=" * 70)
    print(f"📅 Date Range: {start_ymd} ~ {end_ymd} ({len(dates)} days)")
    print(f"📁 Group: {args.group}")
    print(f"🚀 Mode: Group mode with multi-click optimization")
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
        
        await login(page, username, password)
        await open_schedule(page)
        
        # Step 1: 選擇群組模式並加入
        print("\n📋 Step 1: Setting up group mode...")
        await select_group_mode(page)
        await select_group(page, args.group)
        await add_group_to_grid(page)
        print("  ✓ Group added to grid")
        
        # Step 2: 執行批次取消
        print("\n📋 Step 2: Processing dates...")
        results = await process_daily_batch(
            page, dates, args.group, screenshot_path
        )
        
        # 最終截圖
        await page.screenshot(path=str(screenshot_path), full_page=True)
        
        # 統計結果
        completed = sum(1 for r in results if r.get("status") == "completed")
        errors = sum(1 for r in results if r.get("status") == "error")
        
        total_cancelled = sum(
            sum(1 for emp in r.get("verified", {}).get("results", []) 
                if emp.get("target", {}).get("isCancelled"))
            for r in results if r.get("status") == "completed"
        )
        
        output = {
            "summary": {
                "date_range": f"{start_ymd} ~ {end_ymd}",
                "total_days": len(dates),
                "group": args.group,
                "completed_days": completed,
                "error_days": errors,
                "total_cancelled_records": total_cancelled,
            },
            "results": results,
            "screenshot": str(screenshot_path),
        }
        
        print("\n" + "=" * 70)
        print("📊 Summary")
        print("=" * 70)
        print(f"✓ Completed days: {completed}/{len(dates)}")
        print(f"✗ Error days: {errors}")
        print(f"🗑️  Total cancelled records: {total_cancelled}")
        print(f"📸 Screenshot saved: {screenshot_path}")
        print("=" * 70)
        
        print(json.dumps(output, ensure_ascii=False, indent=2))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
