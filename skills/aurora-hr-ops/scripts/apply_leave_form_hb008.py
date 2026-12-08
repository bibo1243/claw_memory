#!/usr/bin/env python3
"""HRHB008S00 特休／假單建立＋送簽＋回讀驗證（2026-09-12 已驗證流程的一般化版本）。

從已驗證會話腳本一般化而來（李冠葦 9/12 特休 510 送簽成功）。
內建本次學到的三個陷阱防護：
  1. SendFlow iframe「單據資訊」欄位本來就是空 → 改核對 iframe URL 參數（DocID/StartDate/EndDate）＋條件面板收件人。
  2. #SendFlowBtn 送出後可能彈原生 confirm()，Playwright 預設 dismiss 會取消送出 → 先掛 page.on("dialog", accept)。
  3. 送出後立即回讀可能仍是「未送出」（寫入延遲）→ 回讀用輪詢，未達成也不自動開新單。

用法範例：
  # 建立並送出全天特休（先查重，發現重複即中止）
  python3 apply_leave_form_hb008.py --mode send \
    --empno 0000000005 --emp-value 'string:0000000005' \
    --date-start 2026/09/12 --date-end 2026/09/12 \
    --note 特休 --agent-no 0000000001

  # 只送出已存在的未送出單（--sno 指定，不建立新單）
  python3 apply_leave_form_hb008.py --mode send-existing --sno 510 \
    --empno 0000000005 --emp-value 'string:0000000005'

  # 半天（上午）特休：--half am（時段 08:00–12:00，依 9/6 單 492 前例）
  # 或自訂 --time-start 08:00 --time-end 12:00（會覆寫 DateDutyclass 的預設時間）

安全設計：
  - 送出前逐項核對（單號、URL 起訖時間、收件人）；任一不符即中止，不按送出。
  - 建立前自動查同員工同日期是否已有假單（任何狀態），有則中止（--force 覆寫）。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path

from playwright.async_api import async_playwright

LOGIN_URL = "https://ih5667-login.aoacloud.com.tw/Home/DeskAuthIndex"
PAGE_URL = "https://erp3.aoacloud.com.tw/HR/HRHB008S00.aspx"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# 憑證來源順序：環境變數 → 既有已驗證本機腳本內的 USERNAME/PASSWORD 指派
CRED_SOURCES = [
    "/Users/leegary/小程序/elearning_scraper/scripts/inspection/inspect_schedule_page.py",
    "/Users/leegary/.agents/skills/aurora-hr-ops/scripts/apply_single_day_shift.py",
]

HALF_TIMES = {"am": ("08:00", "12:00"), "pm": ("13:00", "17:00")}


def load_credentials() -> tuple[str, str]:
    u, p = os.environ.get("AURORA_HR_USERNAME"), os.environ.get("AURORA_HR_PASSWORD")
    if u and p:
        return u, p
    for path in CRED_SOURCES:
        if not Path(path).exists():
            continue
        text = Path(path).read_text(encoding="utf-8", errors="ignore")
        for key, cur in (("USERNAME", u), ("PASSWORD", p)):
            if not cur:
                m = re.search(rf'{key}\s*=\s*"([^"]+)"', text) or re.search(rf"{key}\s*=\s*'([^']+)'", text)
                if m:
                    if key == "USERNAME":
                        u = m.group(1)
                    else:
                        p = m.group(1)
        if u and p:
            return u, p
    raise SystemExit("Missing Aurora HR credentials (env AURORA_HR_USERNAME/PASSWORD or known local sources).")


async def wait_network_idle(page, timeout: int = 15000) -> None:
    from playwright.async_api import TimeoutError as PWTimeout
    try:
        await page.wait_for_load_state("networkidle", timeout=timeout)
    except PWTimeout:
        pass


async def login(page, u: str, p: str) -> None:
    await page.goto(LOGIN_URL, wait_until="domcontentloaded")
    await page.fill("#login_name", u)
    await page.fill("#password", p)
    await page.click("#loginBtn")
    await wait_network_idle(page, 20000)
    await page.wait_for_timeout(2000)


async def ui_search(page, emp_value: str, d1: str, d2: str) -> list[dict]:
    """已驗證查法：員工下拉 + 隱藏日期欄 + GetScope().btnSearch()（不要用 vm.condition 直呼 API）。"""
    await page.select_option("#OrgCtrlmyHoliday_Emp", value=emp_value)
    await page.wait_for_timeout(1200)
    await page.evaluate(
        """([d1, d2]) => {
            const a = document.getElementById('MainContent_txtYmdStart1');
            const b = document.getElementById('MainContent_txtYmdStart2');
            if (a) { a.value = d1; a.dispatchEvent(new Event('input', {bubbles:true})); a.dispatchEvent(new Event('change', {bubbles:true})); }
            if (b) { b.value = d2; b.dispatchEvent(new Event('input', {bubbles:true})); b.dispatchEvent(new Event('change', {bubbles:true})); }
        }""",
        [d1, d2],
    )
    await page.evaluate("() => GetScope().btnSearch()")
    for _ in range(60):
        await asyncio.sleep(0.5)
        busy = await page.evaluate("() => { const s = GetScope(); return !!(s && s.isLoading && s.isLoading()); }")
        if not busy:
            break
    await page.wait_for_timeout(1000)
    return await page.evaluate(
        """() => (GetScope().vm.SearchList || []).map(r => ({
            sno: String(r.sno), emp: r.empno_name, sec: r.sec_name,
            t1: r.hd_tm1, t2: r.hd_tm2, st: r.st_send, state: r.state_name, cnt: r.count_time,
        }))"""
    )


async def create_and_fill(page, args) -> dict:
    return await page.evaluate(
        """async (p) => {
            const setSel = (sel, v) => { const el = document.querySelector(sel); if (!el) throw new Error('missing ' + sel);
                el.value = v; if (window.jQuery) window.jQuery(el).val(v).trigger('change').trigger('chosen:updated');
                el.dispatchEvent(new Event('change', {bubbles:true})); };
            const sleep = ms => new Promise(r => setTimeout(r, ms));
            ApplyBtn(); await sleep(1500);
            DocFlowPersonDropdownList1.SetPersonSelectValue(p.empno);
            setSel('#drpLeaveType', p.leaveType);
            document.querySelector('#txtHd_tm1').value = p.start;
            document.querySelector('#txtHd_tm2').value = p.end;
            document.querySelector('#MainContent_txtNote2').value = p.note;
            document.querySelector('#MainContent_chkAllday').checked = !!p.allday;
            DateDutyclass(); await sleep(2000);
            if (p.timeStart) {  // 覆寫時間下拉
                const [h1, m1] = p.timeStart.split(':'); const [h2, m2] = p.timeEnd.split(':');
                const e1h = document.querySelector('#MainContent_drpHd_tm1_Hour');
                const e1m = document.querySelector('#MainContent_drpHd_tm1_Minute');
                const e2h = document.querySelector('#MainContent_drpHd_tm2_Hour');
                const e2m = document.querySelector('#MainContent_drpHd_tm2_Minute');
                if (e1h && e1m && e2h && e2m) {
                    const set = (el, v) => { el.value = v; el.dispatchEvent(new Event('change', {bubbles:true})); };
                    set(e1h, h1); set(e1m, m1); set(e2h, h2); set(e2m, m2);
                    Time_Set(); await sleep(1800);
                }
            }
            AgentDropdownList.SetAgentSelectValue(p.agent);
            await sleep(500);
            const g = id => document.querySelector(id)?.value || '';
            return {
                emp: g('#DocFlowEmpno'), leaveType: g('#drpLeaveType'),
                start: g('#txtHd_tm1'), end: g('#txtHd_tm2'),
                timeStart: `${g('#MainContent_drpHd_tm1_Hour')}:${g('#MainContent_drpHd_tm1_Minute')}`,
                timeEnd: `${g('#MainContent_drpHd_tm2_Hour')}:${g('#MainContent_drpHd_tm2_Minute')}`,
                total: document.querySelector('#lblTatal')?.innerText || '',
                msg: document.querySelector('#lblmdlMsg')?.innerText || '',
                agent: g('#hidEmpno2'),
            };
        }""",
        {
            "empno": args.empno, "leaveType": args.leave_type,
            "start": args.date_start, "end": args.date_end, "note": args.note,
            "allday": not (args.half or args.time_start),
            "timeStart": args.time_start or (HALF_TIMES[args.half][0] if args.half else None),
            "timeEnd": args.time_end or (HALF_TIMES[args.half][1] if args.half else None),
            "agent": args.agent_no,
        },
    )


def parse_total_days(total: str) -> float:
    m = re.search(r"([\d.]+)", str(total or ""))
    return float(m.group(1)) if m else 0.0


def sno_from_url(url: str) -> str:
    m = re.search(r"DocID=(\d+)", url or "")
    return m.group(1) if m else ""


async def send_via_iframe(page, args, expect_sno: str | None, expect_start: str, expect_end: str):
    """SaveSend → 等iframe → URL+面板核對 → dialog-aware 送出。回傳 (sno, sendUrl, checks_ok)。"""
    await page.evaluate(
        """() => { const s = GetScope(); const bs = angular.element(document.querySelector('#divDocConditionBtn')).scope();
            if (bs?.vm) bs.vm.setSignRule = 'Default'; s.SaveSend(); }"""
    )
    await page.wait_for_timeout(9000)
    await wait_network_idle(page)
    frame = None
    for _ in range(20):
        frame = next((f for f in page.frames if "sign.aoacloud.com.tw/SendFlow" in f.url), None)
        if frame:
            break
        await page.wait_for_timeout(2000)
    if frame is None:
        return None, "", {"iframe": False}
    await frame.wait_for_selector("#SendFlowBtn", state="visible", timeout=60000)
    await frame.wait_for_timeout(4000)
    furl = frame.url
    sno = sno_from_url(furl)
    checks = {
        "iframe": True,
        "sno_matches": (not expect_sno) or (sno == str(expect_sno)),
        "start_matches": f"StartDate={expect_start}" in furl,
        "end_matches": f"EndDate={expect_end}" in furl,
        "kind_HRHB008": "DockindID=HRHB008" in furl,
    }
    panel = await frame.evaluate("() => document.body.innerText")
    if args.agent_name:
        checks["recipient_agent"] = args.agent_name in panel  # 收件人應為代理人/簽核對象
    # 注意：iframe 內「單據資訊」欄位本來就是空的，不要用它判斷載入狀態
    ok = all(checks.values())
    if not ok:
        return sno, furl, checks
    # 原生 confirm() 必須 accept，否則送出被取消
    dialogs: list[dict] = []

    def on_dialog(d):
        dialogs.append({"type": d.type, "message": d.message})
        asyncio.ensure_future(d.accept())

    page.on("dialog", on_dialog)
    await frame.click("#SendFlowBtn")
    await page.wait_for_timeout(4000)
    for sel in ("#btnConfirm", ".btn-ok", "#btnOK", "button:has-text('確定')", "button:has-text('OK')", "button:has-text('送出')"):
        try:
            loc = frame.locator(sel)
            if await loc.count() and await loc.first.is_visible():
                await loc.first.click()
                await page.wait_for_timeout(2000)
                break
        except Exception:
            continue
    await page.wait_for_timeout(4000)
    for label in ("確定", "OK"):
        btn = page.get_by_role("button", name=label)
        if await btn.count():
            try:
                await btn.first.click()
                await page.wait_for_timeout(1500)
            except Exception:
                pass
    page.remove_listener("dialog", on_dialog)
    return sno, furl, checks


async def verify_sent(page, args, sno: str, polls: int = 8, gap: float = 5.0) -> list[dict]:
    """reload 後輪詢回讀：送出有寫入延遲，立即回讀可能仍顯示未送出。"""
    final: list[dict] = []
    for i in range(polls):
        await page.goto(PAGE_URL, wait_until="domcontentloaded")
        await wait_network_idle(page)
        await page.wait_for_timeout(2500)
        rows = await ui_search(page, args.emp_value, args.date_start[:8] + "01" if len(args.date_start) >= 8 else args.date_start, args.date_end)
        final = [r for r in rows if r["sno"] == str(sno)]
        if final and final[0]["st"].strip() not in ("", "0"):
            return final
        if i < polls - 1:
            await page.wait_for_timeout(int(gap * 1000))
    return final


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["send", "send-existing"], default="send")
    ap.add_argument("--empno", required=True)
    ap.add_argument("--emp-value", required=True, help="下拉 option value，形如 string:0000000005")
    ap.add_argument("--date-start", required=True, help="YYYY/MM/DD")
    ap.add_argument("--date-end", required=True, help="YYYY/MM/DD")
    ap.add_argument("--leave-type", default="009", help="009=特休")
    ap.add_argument("--note", default="特休")
    ap.add_argument("--agent-no", default="0000000001", help="代理人員編（預設陳淑錡）")
    ap.add_argument("--agent-name", default="陳淑錡", help="送簽面板收件人核對用")
    ap.add_argument("--half", choices=["am", "pm"], default=None)
    ap.add_argument("--time-start", default=None, help="HH:MM，與 --time-end 搭配覆寫預設時段")
    ap.add_argument("--time-end", default=None)
    ap.add_argument("--sno", default=None, help="mode=send-existing 時的既有單號")
    ap.add_argument("--force", action="store_true", help="跳過同日既有假單檢查")
    args = ap.parse_args()

    u, p = load_credentials()
    expect_start = args.date_start.replace("/", "") + (
        (args.time_start or (HALF_TIMES[args.half][0] if args.half else "08:00")).replace(":", "") + "00"
    )
    expect_end = args.date_end.replace("/", "") + (
        (args.time_end or (HALF_TIMES[args.half][1] if args.half else "17:30")).replace(":", "") + "00"
    )

    async with async_playwright() as pb:
        try:
            browser = await pb.chromium.launch(headless=True)
        except Exception:
            browser = await pb.chromium.launch(headless=True, executable_path=CHROME)
        ctx = await browser.new_context(ignore_https_errors=True, viewport={"width": 1800, "height": 2200}, locale="zh-TW")
        page = await ctx.new_page()
        page.set_default_timeout(45000)
        await login(page, u, p)
        await page.goto(PAGE_URL, wait_until="domcontentloaded")
        await wait_network_idle(page)
        await page.wait_for_timeout(2500)

        result: dict = {"mode": args.mode, "checks": {}, "aborted": None}

        if args.mode == "send":
            # 防重複：建立前查同員工在起訖月份的既有假單
            rows = await ui_search(page, args.emp_value, args.date_start, args.date_end)
            dup = [r for r in rows if r["st"].strip() not in ("4", "8")]  # 駁回/註銷不算
            if dup and not args.force:
                result["aborted"] = "existing_forms_found"
                result["existing"] = dup
                print(json.dumps(result, ensure_ascii=False, indent=1))
                await browser.close()
                return
            filled = await create_and_fill(page, args)
            result["filled"] = filled
            total = parse_total_days(filled.get("total", ""))
            if not filled["emp"] or filled["timeStart"] in ("", ":", "0:0") or total <= 0:
                result["aborted"] = "form_fields_not_populated"
                print(json.dumps(result, ensure_ascii=False, indent=1))
                await browser.close()
                return
        else:
            if not args.sno:
                print(json.dumps({"aborted": "--sno required for send-existing"}, ensure_ascii=False))
                await browser.close()
                return
            rows = await ui_search(page, args.emp_value, args.date_start, args.date_end)
            tgt = [r for r in rows if r["sno"] == str(args.sno)]
            if not tgt or tgt[0]["st"].strip() not in ("", "0"):
                result["aborted"] = "sno_not_found_or_not_unsent"
                result["target"] = tgt
                print(json.dumps(result, ensure_ascii=False, indent=1))
                await browser.close()
                return
            # 已驗證開法：editData2 必須傳整個列物件（內部 EditData(row, row.sno)）
            await page.evaluate(
                "() => { const s = GetScope(); const row = s.vm.SearchList.find(r => String(r.sno) === arguments0); s.editData2(row); }".replace(
                    "arguments0", json.dumps(str(args.sno))
                )
            )
            await page.wait_for_timeout(3500)
            sno_now = await page.evaluate("() => document.querySelector('#MainContent_txtSno')?.value || ''")
            if sno_now != str(args.sno):
                result["aborted"] = "reopen_failed"
                print(json.dumps(result, ensure_ascii=False, indent=1))
                await browser.close()
                return
            expect_start = tgt[0]["t1"].replace("/", "").replace(" ", "").replace(":", "") + "00"
            expect_end = tgt[0]["t2"].replace("/", "").replace(" ", "").replace(":", "") + "00"

        sno, furl, checks = await send_via_iframe(page, args, args.sno if args.mode == "send-existing" else None, expect_start, expect_end)
        result["checks"] = checks
        result["send_url"] = furl[:300]
        if not all(checks.values()):
            result["aborted"] = "iframe_checks_failed"  # 未按送出
            print(json.dumps(result, ensure_ascii=False, indent=1))
            await browser.close()
            return

        final = await verify_sent(page, args, sno or (args.sno or ""))
        result["verify"] = final
        result["sent"] = bool(final and final[0]["st"].strip() not in ("", "0"))
        # 注意：若 checks 全過、已按送出，但 verify 仍「未送出」，先唯讀重查再判斷，不可直接再開新單。
        print(json.dumps(result, ensure_ascii=False, indent=1))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
