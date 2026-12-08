#!/usr/bin/env python3
"""基金會半天休對調：同時改震旦排班（同週期兩格、一次存檔、reload 回讀）＋假表 Google Sheet。

來源：2026-09-12 王姿斐「9/15 下午休 ↔ 9/16 下午休」已驗證流程（aurora-hr-ops 半日對調規則）。
此檔為可重跑範本：改 COURSE 常數區後執行。

依賴：
  - /Users/Shared/codex-skills/aurora-hr-ops/scripts/apply_single_day_shift.py（load_credentials/wait_network_idle）
  - /Users/leegary/小程序/elearning_scraper/scripts/inspection/aurora_screenshot.py（safe_screenshot）
  - playwright；gog CLI（假表寫入）
"""
from __future__ import annotations
import asyncio, json, subprocess, sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, "/Users/Shared/codex-skills/aurora-hr-ops/scripts")
sys.path.insert(0, "/Users/leegary/小程序/elearning_scraper/scripts/inspection")
from apply_single_day_shift import load_credentials, wait_network_idle
from aurora_screenshot import safe_screenshot
from playwright.async_api import async_playwright

# ── 每次任務要改的常數 ──────────────────────────────────────────
EMPNO = "0000000013"          # 王姿斐(114)
CYCLE = "n478"                # 母週期（含兩個目標日）
PLAN = {                      # 目標日 -> {sec: 震旦班別碼, short: 短名, sheet: 假表新值}
    "20260915": {"sec": "b0126", "short": "A_F1", "sheet": ""},       # 下午休 → 全日班
    "20260916": {"sec": "b0065", "short": "A_G3", "sheet": "▽上會"},  # 全日班 → 上午班＋下午休
}
SHEET_ID = "1JnPLKg5HlKWfSymp79Yx66TZVYehBgVjU6ZbKQgaJR0"
SHEET_TAB = "2026.8.27~9.23"
SHEET_NAME_ROW = 19           # 該員工在假表的列號（A 欄姓名）
SHEET_DATE_COLS = {"20260915": "U", "20260916": "V"}  # 日期 -> 欄字母
ART = Path("/Users/leegary/小程序/elearning_scraper/artifacts")
LOGIN_URL = "https://ih5667-login.aoacloud.com.tw/Home/DeskAuthIndex"
SCHED_URL = "https://erp3.aoacloud.com.tw/HR/HRHB007S00.aspx"
# ────────────────────────────────────────────────────────────────

async def add_emp(page):
    await page.evaluate(
        """(empno) => { const el=document.querySelector('#WorkScheduleOrgCtrl_Emp');
            const opt=[...el.options].find(o=>o.value.includes(empno)); el.value=opt.value;
            el.dispatchEvent(new Event('change',{bubbles:true})); }""", EMPNO)
    await page.wait_for_timeout(800)
    await page.get_by_role("button", name="加入").click()
    await page.wait_for_timeout(2600)

async def select_cycle_and_load(page):
    await page.evaluate(
        """(cyc) => { const el=document.querySelector('#selChangeUserCycRange');
            const opt=[...el.options].find(o=>o.value==='string:'+cyc);
            el.value=opt.value; el.dispatchEvent(new Event('change',{bubbles:true})); }""", CYCLE)
    await page.wait_for_timeout(3000)
    await page.evaluate(
        """() => { for (const el of document.querySelectorAll('*')) {
                const s=angular.element(el).scope();
                if (s && typeof s._GetTableRow==='function') { s._GetTableRow(); return; } } }""")
    await page.wait_for_timeout(8000)

async def read_days(page):
    return await page.evaluate(
        """(empno) => {
            for (const el of document.querySelectorAll('*')) {
                const s=angular.element(el).scope();
                if (s && s.vm && s.vm.TableRowsDetail) {
                    const row = s.vm.TableRowsDetail.find(r => r.Empno===empno);
                    if (!row) return {err:'row not found'};
                    return (row.DaysInfo||[]).filter(d=>Object.keys(PLAN_DATES).includes(d.date))
                        .map(d=>({date:d.date, sec:d.sec, kd:d.kd, short:d.NameShort, h:d.WorkHours}));
                }
            }
            return {err:'no scope'};
        }""", EMPNO)

async def apply_cells(page):
    return await page.evaluate(
        """async ({empno, plan}) => {
            function sleep(ms){return new Promise(r=>setTimeout(r,ms));}
            let scope=null;
            for (const el of document.querySelectorAll('*')) {
                const s=angular.element(el).scope();
                if (s && s.vm && s.vm.TableRowsDetail) { scope=s; break; }
            }
            if (!scope) throw new Error('no scope');
            const vm = scope.vm;
            const row = vm.TableRowsDetail.find(r => r.Empno===empno);
            if (!row) throw new Error('row not found');
            function setSelector(code){
                vm.controller.HoliDayClass = true;
                vm.controller.SelDutyClass = code;
                vm.controller.SelAll = false;
                vm.controller.SelHoliDayClass = '4';
                vm.controller.SelHoliDayDutyClass = 'default';
                vm.controller.SelLeaveClass = '';
                vm.chkDutyClass = true;
                vm.chkPstn = false; vm.chkNotes = false; vm.chkCostDpt = false;
                vm.chkPlace = false; vm.chkWorkHoliDay = false;
                vm.HoliDayClassType = '0';
            }
            const applied = {};
            for (const [ymd, cfg] of Object.entries(plan)) {
                const idx = row.DaysInfo.findIndex(d => d.date === ymd);
                if (idx < 0) throw new Error('date not found '+ymd);
                setSelector(cfg.sec);
                scope._SetClass(row.DaysInfo[idx], row.DaysInfo, idx, row.EmpnoName || row.Name, row);
                await sleep(2500);
                const t = row.DaysInfo[idx];
                applied[ymd] = {sec:t.sec, kd:t.kd, short:t.NameShort};
            }
            return applied;
        }""", {"empno": EMPNO, "plan": {k: {"sec": v["sec"]} for k, v in PLAN.items()}})

async def save(page):
    clicked = await page.evaluate(
        """() => { const btns=[...document.querySelectorAll('#btnSave')].filter(b=>b.offsetParent!==null);
            if(!btns.length) return false;
            window.jQuery(btns[0]).trigger('click'); return true; }""")
    print("SAVE_CLICKED:", clicked)
    await page.wait_for_timeout(4000)
    for label in ("確定", "OK"):
        btn = page.get_by_role("button", name=label)
        if await btn.count():
            await btn.first.click()
            await page.wait_for_timeout(1500)
    await page.wait_for_timeout(3000)

def sheet_write(ymd: str, value: str):
    col = SHEET_DATE_COLS[ymd]
    rng = f"'{SHEET_TAB}'!{col}{SHEET_NAME_ROW}"
    args = ["/opt/homebrew/bin/gog", "-y", "--no-input", "sheets", "update", SHEET_ID, rng, value if value else "|"]
    r = subprocess.run(args, capture_output=True, text=True)
    print("SHEET_WRITE", ymd, repr(value), r.stdout.strip()[:80], r.stderr.strip()[:80])
    rb = subprocess.run(["/opt/homebrew/bin/gog", "--json", "--results-only", "sheets", "get", SHEET_ID, rng],
                        capture_output=True, text=True)
    print("SHEET_READBACK", ymd, rb.stdout.strip()[:80])

async def main():
    u, pw = load_credentials(SimpleNamespace(username=None, password=None))
    out = ART / f"swap_halfday_{sorted(PLAN)[0]}_{sorted(PLAN)[-1]}"
    out.mkdir(parents=True, exist_ok=True)
    global PLAN_DATES
    PLAN_DATES = list(PLAN)
    async with async_playwright() as p:
        try:
            b = await p.chromium.launch(headless=True)
        except Exception:
            b = await p.chromium.launch(headless=True, executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        ctx = await b.new_context(ignore_https_errors=True, viewport={"width": 1800, "height": 2400}, locale="zh-TW")
        page = await ctx.new_page()
        page.set_default_timeout(45000)
        await page.goto(LOGIN_URL, wait_until="domcontentloaded")
        await page.fill("#login_name", u)
        await page.fill("#password", pw)
        await page.click("#loginBtn")
        await wait_network_idle(page, 20000)
        await page.goto(SCHED_URL, wait_until="domcontentloaded")
        await wait_network_idle(page)
        await page.wait_for_timeout(3000)

        await add_emp(page)
        await select_cycle_and_load(page)
        before = await read_days(page)
        print("BEFORE:", json.dumps(before, ensure_ascii=False))
        if isinstance(before, dict):
            print("ABORT: 讀不到現況"); await b.close(); return

        applied = await apply_cells(page)
        print("APPLIED:", json.dumps(applied, ensure_ascii=False))
        if not all(applied.get(d, {}).get("sec") == cfg["sec"] for d, cfg in PLAN.items()):
            await safe_screenshot(page, path=str(out/"apply_mismatch.png"), full_page=True)
            print("ABORT: 套班後格狀態不符，未存檔"); await b.close(); return

        await save(page)
        await page.reload(wait_until="domcontentloaded")
        await wait_network_idle(page)
        await page.wait_for_timeout(2500)
        await add_emp(page)
        await select_cycle_and_load(page)
        after = await read_days(page)
        print("AFTER:", json.dumps(after, ensure_ascii=False))
        checks = {}
        if isinstance(after, list):
            m = {d["date"]: d for d in after}
            for ymd, cfg in PLAN.items():
                d = m.get(ymd, {})
                checks[ymd] = (d.get("sec") == cfg["sec"] and d.get("short") == cfg["short"] and d.get("kd") == "1")
        print("CHECKS:", json.dumps(checks, ensure_ascii=False))
        await safe_screenshot(page, path=str(out/"verified.png"), full_page=True)
        (out/"result.json").write_text(json.dumps({"before": before, "applied": applied, "after": after, "checks": checks}, ensure_ascii=False, indent=2), encoding="utf-8")
        await b.close()

    if all(checks.values()):
        for ymd, cfg in PLAN.items():
            sheet_write(ymd, cfg["sheet"])
        print("DONE: 震旦＋假表皆已同步")

if __name__ == "__main__":
    asyncio.run(main())
