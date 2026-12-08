---
name: aurora-monthly-payroll-close
description: Run or verify Aurora monthly attendance close and payroll processing when the user asks to close a month, calculate payroll, or export/import payroll files.
argument-hint: "[YYYY/MM]"
disable-model-invocation: true
allowed-tools: Read, Grep, Bash
---

# Aurora monthly payroll close

## When to use

Use for authorized Foundation Aurora HR attendance close, payroll calculation, import, export, or close-out work. Do not use it for local `foundation-final-payroll` estimates, which are not Aurora writes.

## Inputs / context

1. Confirm the target month, payroll group/payment date, authority to make live changes, and whether unfinished attendance documents may be included.
2. Capture the current Aurora status and preserve the source workbook/export path before any irreversible operation.
3. Check whether an unresolved attendance exception can affect the month; for example, a missing clock-out may remain absent if its approved correction was entered as clock-in.

## Procedure

1. In `HRHB004S00.aspx`, select the explicit target month. Do not accept a defaulted prior month.
2. Run and read back each stage: 班別資料重整 → 單據資料重整 → 整月日出勤計算 → 月出勤計算. Record `成功。最後計算時間` for every stage.
3. If Aurora warns of `未結單據`, stop unless the user explicitly authorizes continuing. Record the warning and authority.
4. At Step 4 `出勤關帳`, close only after the calculation state and intended month are visible. Verify Aurora’s `關檔成功` confirmation and disabled close control.
5. In payroll/disbursement, select the correct month/group/date. Export/download first when needed; opening an `.xls` is not an import or saved change.
6. Run payroll calculations one at a time and wait for an explicit completion state. Preserve the result/export identifiers. Treat an in-progress indicator as incomplete.
7. For import/upload or payment/close-out, require separate explicit authorization and reread the resulting Aurora batch; local 127.0.0.1 imports never establish an Aurora upload.

## Efficiency plan

- Start with `HRHB004S00.aspx`, then the specific payroll/disbursement page; avoid broad repo searches.
- Keep a one-line stage log with month, timestamp, result, and evidence screenshot/export.
- Stop immediately on wrong default month, unresolved authority, or non-completing calculation; report the exact stage instead of retrying blindly.

## Pitfalls and fixes

- `未結單據` warning -> do not infer authorization from prior work; get a clear go-ahead, then record it.
- Attendance refresh succeeded but absence persists -> inspect correction direction, scheduled shift, and daily status before re-closing.
- Local payroll view says imported -> it is only a local review unless Aurora shows the upload/batch readback.
- Payroll calculation starts but has no final result -> leave it in-progress; do not call the month paid or closed.

## Verification checklist

- [ ] Target month and payroll group/date visibly match the request.
- [ ] All four attendance calculation stages have explicit successful readback.
- [ ] Attendance close has `關檔成功` evidence, if authorized.
- [ ] Each payroll calculation has a finished result, not only a started/process state.
- [ ] Any export/import/payment action has a saved Aurora batch/file readback.
- [ ] Report unresolved exceptions and any stage not actually verified.
