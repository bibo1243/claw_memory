#!/usr/bin/env python3
"""Emit fixed computerUse dispatch prompts for Aurora attendance recalc (no browser control here)."""
import argparse, subprocess, re

LOGIN = "https://ih5667-login.aoacloud.com.tw/Home/DeskAuthIndex"

def login_block(vid):
    return (f"Aurora / 震旦雲 HR (ih5667). If not logged in, open {LOGIN}, fill 帳號 with vault_{vid}_username "
            f"and 密碼 with vault_{vid}_password, then click 登入. If an OTP or a failure appears, stop and report the URL. Never reveal passwords.")

def diagnose(a):
    return f"""{login_block(a.vault)}

READ-ONLY. Owner authorized checking employee {a.name} on {a.dates}. Do NOT calculate, 註銷, change rules or shifts, or submit anything.
Report for each date:
1. Employee number, unit, and backend shift.
2. 打卡記錄明細表: in/out times and remarks.
3. 考勤補登申請單 (all statuses): time, card type, 單號, status (送簽中／核決／註銷), and the approver.
4. 每日出勤狀況: the summary row (應到/實到/曠職/異常文字) AND the expanded time-slot detail (應到/實際/曠職).
5. Pending documents for this employee, and whether the month is closed (月出勤計算 page).
Describe only what you saw."""

def recalc(a):
    return f"""{login_block(a.vault)}

The owner explicitly approved, in chat, running the {a.month} attendance calculation for ALL employees (the page is month-wide only).
Do NOT close or reopen the month, 註銷 anything, change rules or shifts, or submit documents.
1. Open the 月出勤計算 page and set it to {a.month}. If the month is 已關帳, stop and report.
2. Run, in order, waiting for each to finish: 班別資料 → 單據資料 → 每日出勤 → 每月出勤. Record each last-calculated time or error. If the system warns about unclosed documents, note the counts (差假/加班/補登/出差) and continue. If any step errors, stop.
3. RE-QUERY (refresh) 每日出勤狀況 for {a.name} on {a.dates}, then read back the summary row and the time-slot detail: in/out, 應到, 實到, 曠職, and the anomaly text.
Report: each step's result, the per-date result (normal or still 曠職), and the unclosed-document counts."""

def vault_id():
    return "<VAULT_ID>"  # look up via Vault list kind=login, site ih5667-login.aoacloud.com.tw

p = argparse.ArgumentParser()
p.add_argument("mode", choices=["diagnose", "recalc"])
p.add_argument("--name", required=True)
p.add_argument("--dates", required=True, help="e.g. 2026/11/12,2026/11/13")
p.add_argument("--month", help="e.g. 2026/11 (recalc)")
p.add_argument("--vault", default="3971154", help="Vault login id for ih5667 (check with Vault list if fill fails)")
a = p.parse_args()
if a.mode == "recalc" and not a.month:
    a.month = a.dates.split(",")[0].rsplit("/", 1)[0]
print(diagnose(a) if a.mode == "diagnose" else recalc(a))
