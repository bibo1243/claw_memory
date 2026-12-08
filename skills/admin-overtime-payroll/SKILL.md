---
name: admin-overtime-payroll
description: 處理慈光基金會加班費明細 Excel、薪資月薪、年資加給、國定假日加班費、午晚值、休假日加班、請假扣除薪資與備註條列。Use when the user asks to make or revise 基金會加班費明細, 行政組加班費明細, 薪資表, 月薪, 年資備註, 國假加班費, 午晚值, 值班, 加班倍率, or 扣薪/請假 entries in Excel workbooks.
---

# Admin Overtime Payroll

## Scope

Use this skill for the local foundation overtime payroll workbook series, especially files like:

`/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/0薪資表/<民國年月>/<民國年月>基金會加班費明細v*.xlsx`

Older months may still use filenames like `<民國年月>行政組加班費明細v*.xlsx`, but new files should prefer the `基金會加班費明細` naming.

Work primarily with the target month sheet such as `115.04`, and its paired duty sheet such as `115.04值班值夜班表`.

## Excel Safety

- Preserve existing formulas, workbook styles, and historical month sheets unless the user explicitly asks to change them.
- Use `openpyxl` for targeted workbook edits.
- Before editing, inspect the target row by name and verify the row still contains the expected person.
- After editing, reopen the workbook and print the changed cells to verify values and formulas.
- If a temporary Excel lock file like `~$...xlsx` exists, reading may still work. If saving fails, ask the user to close Excel/OneDrive sync for that file.

## Core Columns

Typical target month sheet columns:

- `A`: 姓名
- `C`: 月薪
- `D`: 年資備註
- `E`: 日薪, usually `=C#/30`
- `F`: 時薪, usually `=ROUND(C#/30/8,0)`
- `G`: 國定假日
- `J`: 平日*1.34
- `K`: 平日*1.67
- `O`: 加班費小計
- `T`: 扣除工時/扣除薪資說明
- `U`: 時數
- `V`: 時薪
- `W`: 小計
- `X`: 國定假日/加班時數/加班費文字說明
- `Z`: 合計
- `AB`: 最終合計
- `AC`: 備註

## Multiplier Rules

- 休假日或一般加班 6 小時: first 2 hours go to `1.34`; remaining 4 hours go to `1.67`.
- 3 小時加班: `1.34x2 + 1.67x1`.
- 2 小時加班: `1.34x2`.
- 午晚值 from the paired duty sheet usually contributes `2x1.34 + 1x1.67` per duty.
- Add manual extra hours by increasing the existing `J` and `K` formulas, not by replacing linked duty-sheet formulas.

Example for a row already containing a duty lookup:

```excel
J21 = IFERROR(INDEX('115.04值班值夜班表'!$B$3:$B$11,MATCH(A21,'115.04值班值夜班表'!$A$3:$A$11,0)),0)*2+4
K21 = IFERROR(INDEX('115.04值班值夜班表'!$B$3:$B$11,MATCH(A21,'115.04值班值夜班表'!$A$3:$A$11,0)),0)+5
```

This means the normal duty lookup plus manual additions of `1.34x4` and `1.67x5`.

Known 115.05 example for 劉春燕:

- Approved overtime items were:
  - `4/8 會務會議 2小時`, previous month and not reported in April
  - `5/8 CRC課程 09:00-12:00`, `180分`
  - `5/13 行政組會議 10:00-12:00`, `120分`
  - `5/15 會務會議 09:00-11:00`, `120分`
- Write the notes in this order:
  1. `補4/8會務會議2小時（1.34x2，上月未報）`
  2. `5/8 CRC課程3小時（1.34x2+1.67x1）`
  3. `5/13行政組會議2小時（1.34x2）`
  4. `5/15會務會議2小時（1.34x2）`
- For the formula row already linked to the duty sheet, this became:

```excel
J21 = IFERROR(INDEX('115.05值班值夜班表'!$B$3:$B$11,MATCH(A21,'115.05值班值夜班表'!$A$3:$A$11,0)),0)*2+8
K21 = IFERROR(INDEX('115.05值班值夜班表'!$B$3:$B$11,MATCH(A21,'115.05值班值夜班表'!$A$3:$A$11,0)),0)+1
```

This means the normal duty lookup plus manual additions of `1.34x8` and `1.67x1`.

## Prior-Month Duty Corrections

When an already-paid month has a late-duty discrepancy, preserve both the historical correction and the current-month settlement:

1. Correct the original month first. Add or subtract the actual hours in `J` for hours within the first-two-hour `1.34` interval; keep the duty lookup formula and append the manual adjustment, for example `+1.5` or `-1.5`.
2. Recalculate the original month's `Z` and `AB` from the full row. Do not compute the payment difference only as `hours x rate`: row-level rounding can create a one-dollar difference.
3. In the settlement month, use the `Y` `補值班` field for the exact difference between the corrected and originally paid `AB` totals, calculated with the original work month's pay basis. Update that row's `X` narrative and `Z` total formula to include `+Y#`, then verify `AB`.
4. Record the source date, hours, multiplier, original-month pay basis, original total, corrected total, and whether the current-month item is a supplement or recovery in numbered `AC` notes on both months.
5. Keep positive supplements and negative recovery adjustments explicitly signed in `Y`; never hide a recovery by changing unrelated duty or national-holiday amounts.

Known 115.07 correction:

- 林紀騰, `7/27` late duty omitted `1.5` hours: add `1.5` to `J`; calculate with the July monthly salary `56,150`, so `ROUND((56,150/30/8)*1.34*1.5,0)=470`. The July historical total changes `0 -> 470`; carry `+470` in September `Y`.
- 李鳳翎, `7/27` late duty was over-counted by `1.5` hours: subtract `1.5` from `J` while retaining the final `K` `1.67x1` hour. The complete duty is `1.34x2 + 1.67x1 = 996`; actual time is `1.34x0.5 + 1.67x1 = 535`; the recovery is `996 - 535 = 461`. July total changes `4,981 -> 4,520`, so carry `-461` as the September recovery. The difference is `461`, not a separately rounded `460`, because the full `J` amount is recalculated.

When a proposed formula uses a different month's salary, verify the work date and salary basis before changing the settlement. For retroactive overtime, use the original work month's salary; retain the unrounded `C/30/8` value through multiplication and round only the final currency amount.

## Rounding and Statutory Payment Floor

- Do not calculate statutory overtime from the displayed rounded `F` hourly cell. Use the unrounded expression `C#/30/8` in the payable formula; `F` is for display only.
- Add every applicable component first: `J*1.34*(C/30/8) + K*1.67*(C/30/8) + E*G + O + P*300 + Q*450 + R*693 + (C/30/8)*S - W + Y`. `E` is the displayed daily wage after its required round-up and must be used for national-holiday or other day-based pay; keep the unrounded hourly expression only for hourly overtime.
- Apply `ROUNDUP(total,0)` only once to the final positive payable amount in `AB`. Never use `ROUND` or `ROUNDDOWN` when it can reduce overtime pay below the calculated amount.
- Update the `X` narrative to show the unrounded subtotal and the final unconditional-round-up amount. Keep `AA` as an informational decimal field only.
- When converting an existing sheet, compare every prior and corrected `AB` total. A correction based on the true unrounded hourly wage can be lower than an earlier over-calculation that used a pre-rounded `F`; report every increase and decrease to the user before closing.

Known 115.09 conversion:

- 林紀騰 `7/27` supplement: `56,150/30/8*1.34*1.5 = 470.25625`, final `ROUNDUP` amount `471`.
- The `115.09` rows use raw monthly salary calculations in `Z` and `ROUNDUP(Z#,0)` in `AB`.

## National Holiday Rules

If the user says someone has no national holiday overtime, set `G` to `0` for that row.

Known fixed-no-national-holiday rows from the 115.04 work:

- 陳柔安
- 林彥秀
- 周憓鈺
- 白梅芳

For April 115.04, 春燕 and 小蓮 had rested on the holidays, so set their `G` to `0`.

When a row has national holiday overtime (`G` not empty and not `0`), add these separate numbered note items in `AC`:

```text
國假加班費：
4月3日（五）：兒童節補假（視同國定假日）。
4月6日（一）：清明節補假（視同國定假日）。
```

Known 115.05 Labor Day rule:

- For `5/1` 勞動節 in `115.05`, everyone gets `G=1` except:
  - 陳柔安
  - 林彥秀
  - 周憓鈺
  - 白梅芳
  - 劉春燕
- For those excluded rows, keep `G=0` and do not add the Labor Day national-holiday note.
- For all other rows, add these numbered note items in `AC`:

```text
國假加班費：
5月1日（五）：勞動節（國定假日）。
```

## Seniority Pay Rules

When the user says a person reaches seniority:

- Update `C` 月薪 by adding the seniority amount.
- Update `D` 年資備註 with the amount, usually numeric.
- Add an `AC` numbered note explaining the date and amount.
- Treat `D` as the current target month's seniority-change marker, not a permanent salary-history field. When preparing or rolling a new month, compare the target tab month with each `B` 到職日: if a non-empty `D` belongs to a prior-month anniversary, clear only `D`; retain the already-adjusted `C` monthly salary and the historical `AC` explanation. Keep `D` only for the target month's anniversary changes.

Known 115.04 examples:

- 王姿斐: add `600`; month salary `45500 -> 46100`; `D=600`; note `4/11年資加給+600元`.
- 白梅芳: group leader seniority uses `700`; month salary `54800 -> 55500`; `D=700`; note `4/28年資加給+700元（組長年資）`.

For 白梅芳 salary basis from LINE attachment `2025.03.10白律師談話.pdf`:

- 正式期本俸（組長職位）: `41,200`
- 年資加給: `700 x 12 = 8,400`
- Basis: `律師24年，採用12年`
- 證照加給（律師高考）: `5,200`
- Formal monthly salary before the next seniority increment: `54,800`

## Leave Deduction Rules

For hourly leave deductions:

- Put the leave reason in `T`.
- Put hours in `U`.
- Put `=F#` in `V`.
- Put `=U#*V#` in `W`.
- Update `X` and `Z` formulas to subtract `W#`.
- Use the wording `扣除薪資`, not `請假扣薪`, when the user asks for deduction wording.
- Add a numbered `AC` note with dates, reason, total hours, hourly wage, and amount.

If the user specifies that leave is for reference only (for example, "只寫備註" or "不用扣加班費"), do not populate `T:W` and do not reduce `X`, `Z`, or `AB`; retain only the concise leave record in `AC`.

Known 115.04 example for 王元鼎:

- `4/13、4/15、4/20、4/24、4/29請假（接孩子），各1小時`
- Total `5` hours.
- With monthly salary `49,200`, hourly wage is `ROUND(49200/30/8,0)=205`.
- Deduction: `5 x 205 = 1,025`.

## Notes Format

Always write `AC` 備註 as numbered items with line breaks inside the cell:

```text
1. First item
2. Second item
3. 國假加班費：
4. 4月3日（五）：兒童節補假（視同國定假日）。
5. 4月6日（一）：清明節補假（視同國定假日）。
```

Do not write multiple unrelated notes in one paragraph separated only by semicolons. Preserve existing note items, renumber them after edits, and enable wrap text on the cell.

For user-facing payroll notes, use plain language: state the relevant date/time, hours, approval status, reason, and final whole-dollar amount. Do not include spreadsheet formulas, multiplier arithmetic, pre-rounding decimals, or internal Aurora/震旦 application numbers unless the user specifically requests them.

When a monthly薪資表 is the source for overtime-detail notes, pair every employee by normalized name, never by source and target row number. Reconcile the full target roster before writing. For an approved leave that requires a monetary deduction, put the leave reason in `T`, hours in `U`, hourly wage in `V`, deduction in `W`, and include a short plain-language `AC` note stating the leave dates, hours, and final扣除薪資 amount.

For a retroactive salary-basis correction that is requested as notes only, keep all historical overtime hours and payable cells unchanged. Reconstruct the effective salary month by month from the dated pay changes (for example, an education allowance first, then a later seniority increment); do not apply a later increment to earlier months. Recalculate each affected month from its national-holiday and overtime components, using the historical month's final rounding rule, and append the per-month shortfall to the note cell. State clearly that it is a note only and was not included in that month's overtime payment.

When the user later authorizes payment of a consolidated retroactive shortfall, record the total in the current settlement month's monetary adjustment field (`Y` where that layout is used), not in overtime-hours columns. Keep the settlement formula additive, label it `前期加班費補撥` in the `X` narrative, and add an `AC` note showing the covered period and total amount.

If the user will process a prior-month adjustment separately, clear any amount already placed in the current sheet's adjustment field (`Y`) so it is not included in the overtime total. Keep a short `AC` note with the amount and the statement `另行處理，未計入本月加班費`.

## Verification Checklist

After saving:

1. Reopen the workbook.
2. Print changed rows with key columns: `A`, `C`, `D`, `G`, `J`, `K`, `T:W`, `X`, `Z`, `AB`, `AC`.
3. Confirm excluded national holiday rows have `G=0` and no national holiday note.
4. Confirm rows with `G>0` have numbered national holiday notes.
5. Confirm deduction formulas subtract `W#` in both the text explanation and total formula.
