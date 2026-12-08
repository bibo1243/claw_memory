#!/usr/bin/env python3
"""
Aurora HR Schedule Canceler
取消指定員工在指定日期區間內的所有排班

Usage:
    python cancel_schedule_range.py \
        --start-date 20260212 \
        --end-date 20260311 \
        --employee '員工A(101)::0000000001' \
        --employee '員工B(102)::0000000002' \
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

    @property
    def name(self) -> str:
        if "(" in self.label:
            return self.label.split("(", 1)[0].strip()
        return self.label.strip()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cancel work schedule for one or more employees in a date range."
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
        "--employee",
        action="append",
        required=True,
        help="Employee in the format 'Name(Code)::Empno'. Repeat for multiple employees.",
    )
    parser.add_argument(
        "--group",
        default="",
        help="Optional group name for reporting (e.g., '份兒家-保育股').",
    )
    parser.add_argument(
        "--screenshot",
        default="artifacts/screenshots/cancel_schedule_verified.png",
    )
    parser.add_argument("--username")
    parser.add_argument("--password")
    parser.add_argument("--headful", action="store_true", help="Run browser in headful mode.")
    parser.add_argument(
        "--batch-mode",
        choices=["daily", "employee"],
        default="daily",
        help="'daily': process all employees per date then save. 'employee': process all dates per employee then save.",
    )
    return parser.parse_args()


def normalize_ymd(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if len(digits) != 8:
        raise SystemExit(f"Invalid date: {value}")
    return digits


def parse_employee(value: str) -> TargetEmployee:
    if "::" not in value:
        raise SystemExit(f"Invalid --employee value: {value}. Use 'Label::Empno'.")
    label, empno = value.split("::", 1)
    label = label.strip()
    empno = empno.strip()
    if not label or not empno:
        raise SystemExit(f"Invalid --employee value: {value}. Use 'Label::Empno'.")
    return TargetEmployee(label=label, empno=empno)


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
    await page.wait_for_timeout(2000)


async def add_employee_to_grid(page, label: str) -> None:
    await page.select_option("#WorkScheduleOrgCtrl_Emp", label=label)
    await page.wait_for_timeout(800)
    await page.get_by_role("button", name="加入").click()
    await page.wait_for_timeout(2600)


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
        """(el) => Array.from(el.options).map(o => ({
            value: String(o.value || '').replace(/^string:/, ''),
            text: o.text.trim()
        }))"""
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
    """
    選擇「取消」模式
    根據使用者截圖：點擊「班别」下拉，選擇「取消」
    """
    # 方法 1：嘗試直接選擇下拉選單中的「取消」選項
    try:
        await page.select_option("#selDutyClass", "cancel")
        await page.wait_for_timeout(500)
        return
    except Exception:
        pass
    
    # 方法 2：使用 JavaScript 設定取消模式
    await page.evaluate("""
        () => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;
            
            // 設定為取消模式
            vm.controller.HoliDayClass = true;
            vm.controller.SelDutyClass = 'cancel';  // 或空值表示取消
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
            
            // 觸發 Angular 更新
            scope.$apply();
        }
    """)
    await page.wait_for_timeout(500)


async def cancel_single_day_schedule(
    page, cycle: str, target_ymd: str, target_empno: str
) -> dict[str, object]:
    """
    取消單一員工單一日的排班
    """
    return await page.evaluate(
        """async ({ cycle, ymd, empno }) => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;

            // 設定週期
            vm.query.GroupByCycle = cycle;
            scope._GetTableRow();
            await new Promise(resolve => setTimeout(resolve, 8000));

            // 找到目標員工行
            const row = vm.TableRowsDetail.find(r => r.Empno === empno);
            if (!row) throw new Error('target row not found');

            // 找到目標日期索引
            const idx = row.DaysInfo.findIndex(d => d.date === ymd);
            if (idx < 0) throw new Error('target date not found in cycle');

            const cell = row.DaysInfo[idx];
            
            // 檢查是否已有排班
            const hadSchedule = cell.sec && cell.sec !== '';
            const beforeSec = cell.sec;
            const beforeShort = cell.NameShort;
            
            // 設定取消模式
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

            // 套用取消
            scope._SetClass(cell, row.DaysInfo, idx, row.EmpnoName || row.Name, row);
            await new Promise(resolve => setTimeout(resolve, 2500));

            // 檢查取消結果
            const target = row.DaysInfo[idx];
            return {
                row: row.EmpnoName || row.Name,
                hadSchedule: hadSchedule,
                before: {
                    sec: beforeSec,
                    short: beforeShort
                },
                after: {
                    date: target.date,
                    sec: target.sec,
                    kd: target.kd,
                    hdsec: target.HdSec,
                    short: target.NameShort,
                    isCancelled: !target.sec || target.sec === ''
                }
            };
        }""",
        {"cycle": cycle, "ymd": target_ymd, "empno": target_empno},
    )


async def verify_cancelled_schedule(
    page, cycle: str, target_ymd: str, target_empno: str
) -> dict[str, object]:
    """
    驗證排班是否已成功取消
    """
    return await page.evaluate(
        """async ({ cycle, ymd, empno }) => {
            const scope = angular.element(document.querySelector('#divWorkScheduleTable')).scope();
            const vm = scope.vm;

            vm.query.GroupByCycle = cycle;
            scope._GetTableRow();
            await new Promise(resolve => setTimeout(resolve, 8000));

            const row = vm.TableRowsDetail.find(r => r.Empno === empno);
            if (!row) throw new Error('target row not found after reload');
            
            const target = row.DaysInfo.find(d => d.date === ymd);
            if (!target) throw new Error('target date missing after reload');

            return {
                row: row.EmpnoName || row.Name,
                target: {
                    date: target.date,
                    sec: target.sec,
                    kd: target.kd,
                    hdsec: target.HdSec,
                    short: target.NameShort,
                    isCancelled: !target.sec || target.sec === ''
                }
            };
        }""",
        {"cycle": cycle, "ymd": target_ymd, "empno": target_empno},
    )


async def save_page(page) -> None:
    await page.click("#btnSave")
    await page.wait_for_timeout(2500)
    await dismiss_common_modals(page)


async def process_daily_batch(
    page,
    dates: list[str],
    employees: list[TargetEmployee],
    screenshot_path: Path,
) -> list[dict]:
    """
    逐日批次處理：對每個日期，處理所有員工，然後存檔
    """
    results = []
    
    for target_ymd in dates:
        date_str = f"{target_ymd[:4]}-{target_ymd[4:6]}-{target_ymd[6:]}"
        print(f"\n📅 Processing date: {date_str}")
        
        # 推導週期（每個日期可能不同）
        first_emp = employees[0]
        await add_employee_to_grid(page, first_emp.label)
        cycle_info = await infer_cycle(page, target_ymd)
        cycle_code = cycle_info["value"]
        
        date_results = {
            "date": target_ymd,
            "cycle": cycle_info,
            "employees": [],
        }
        
        # 對每個員工取消該日排班
        for employee in employees:
            print(f"  👤 {employee.name}...", end=" ")
            
            # 確保員工在網格中
            await add_employee_to_grid(page, employee.label)
            
            # 執行取消
            try:
                result = await cancel_single_day_schedule(
                    page, cycle_code, target_ymd, employee.empno
                )
                date_results["employees"].append({
                    "name": employee.name,
                    "empno": employee.empno,
                    "result": result,
                    "status": "cancelled" if result["after"]["isCancelled"] else "failed",
                })
                print("✓" if result["after"]["isCancelled"] else "✗")
            except Exception as e:
                date_results["employees"].append({
                    "name": employee.name,
                    "empno": employee.empno,
                    "error": str(e),
                    "status": "error",
                })
                print(f"Error: {e}")
        
        # 存檔
        print(f"  💾 Saving...", end=" ")
        await save_page(page)
        print("✓")
        
        # 重新整理並驗證
        print(f"  🔍 Verifying...", end=" ")
        await page.reload(wait_until="domcontentloaded")
        await wait_network_idle(page)
        await page.wait_for_timeout(1800)
        
        for emp_result in date_results["employees"]:
            if emp_result["status"] != "error":
                await add_employee_to_grid(page, emp_result["name"])
                verified = await verify_cancelled_schedule(
                    page, cycle_code, target_ymd, emp_result["empno"]
                )
                emp_result["verified"] = verified
                emp_result["status"] = "verified" if verified["target"]["isCancelled"] else "verify_failed"
        
        print("✓")
        results.append(date_results)
        
        # 重新開啟排班頁面準備下一天
        await open_schedule(page)
    
    return results


async def main() -> None:
    args = parse_args()
    username, password = load_credentials(args)
    
    start_ymd = normalize_ymd(args.start_date)
    end_ymd = normalize_ymd(args.end_date)
    dates = get_date_range(start_ymd, end_ymd)
    employees = [parse_employee(item) for item in args.employee]
    
    screenshot_path = Path(args.screenshot)
    screenshot_path.parent.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("🗑️  Aurora HR Schedule Canceler")
    print("=" * 60)
    print(f"📅 Date Range: {start_ymd} ~ {end_ymd} ({len(dates)} days)")
    print(f"👥 Employees: {len(employees)}")
    for emp in employees:
        print(f"   - {emp.label} ({emp.empno})")
    if args.group:
        print(f"📁 Group: {args.group}")
    print(f"📸 Screenshot: {screenshot_path}")
    print("=" * 60)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=not args.headful)
        ctx = await browser.new_context(
            ignore_https_errors=True,
            viewport={"width": 1800, "height": 2400},
            locale="zh-TW",
        )
        page = await ctx.new_page()
        page.set_default_timeout(30000)
        
        await login(page, username, password)
        await open_schedule(page)
        
        # 執行取消（逐日批次）
        results = await process_daily_batch(
            page, dates, employees, screenshot_path
        )
        
        # 最終截圖
        await page.screenshot(path=str(screenshot_path), full_page=True)
        
        # 統計結果
        total_cancelled = sum(
            1 for d in results 
            for e in d["employees"] 
            if e.get("status") == "verified"
        )
        total_failed = sum(
            1 for d in results 
            for e in d["employees"] 
            if e.get("status") != "verified"
        )
        
        output = {
            "summary": {
                "date_range": f"{start_ymd} ~ {end_ymd}",
                "total_days": len(dates),
                "total_employees": len(employees),
                "total_cancelled": total_cancelled,
                "total_failed": total_failed,
            },
            "dates": dates,
            "employees": [{"label": e.label, "empno": e.empno} for e in employees],
            "results": results,
            "screenshot": str(screenshot_path),
        }
        
        print("\n" + "=" * 60)
        print("📊 Summary")
        print("=" * 60)
        print(f"✓ Cancelled: {total_cancelled}")
        print(f"✗ Failed: {total_failed}")
        print(f"📸 Screenshot saved: {screenshot_path}")
        print("=" * 60)
        
        print(json.dumps(output, ensure_ascii=False, indent=2))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
