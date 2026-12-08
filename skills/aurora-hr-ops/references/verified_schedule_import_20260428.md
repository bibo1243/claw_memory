# 2026-04-28 震旦批次排班實戰流程

來源：Codex 對話 `更新震旦班表代號`，session:
`/Users/leegary/.codex/sessions/2026/04/28/rollout-2026-04-28T19-20-18-019dd3d1-8a39-7130-8ce7-7d705e1d07e7.jsonl`

這份記錄整理 2026-05-01 到 2026-05-06 兒家、少家、基金會班表批次寫入震旦 HR 的已驗證做法。

## 適用時機

- 使用者說「排班到震旦系統」、「匯入 5/1-5/6 班表」、「更新震旦班表代號」。
- 來源包含兒家保育/生輔、兒家社工心輔、少家、基金會行政/膳務等班表。
- 來源代號已改成 v6 規則，需要使用 `A_A1`、`B_C1`、`C_A3`、`D_A2` 這類完整短碼。

## 必讀來源

- 代號表：`references/shift_code_prefixes_v6_20260423.md`
- 排班基礎流程：`references/work_scheduling.md`
- 可重用同步器：`/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/aurora-schedule-dashboard/server/sync_schedule_entries_to_aurora.py`
- 2026-04-28 來源資料夾：`/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/Inbox/2026.04.28（二）處理特休的謄入/匯入5.1-5.6班表`

## 核心規則

- v6 文件代號不可直接寫成舊 `b000x`。來源 `C1` 要先依機構轉成完整短碼，例如兒少之家 `B_C1`、少年家園 `C_C1`。
- 震旦頁面顯示短碼是 `name_short`，實際寫入欄位仍是內部 `sec`，例如已驗證 `B_C1=b0084`、`B_C2=b0085`、`B_A2=b0072`、`B_C5=b0088`。
- 同步器應接受完整短碼，從 live `vm.WrokScheduleClassInfo` 建立 `name_short -> sec` 對照，再寫入內部 `sec`，驗證時同時接受 `NameShort == requestedShiftCode` 或 `sec == resolvedShiftCode`。
- 若 live 班別清單找不到短碼，先確認是否需要在班別設定補建；不要回退使用已停用的舊 `b0001-b0040`。
- 2026-04-28 基金會案例中補建了 `A_A1`、`A_A6`、`A_A7`，後續實際解析為 `A_A1=b0120`、`A_A6=b0121`、`A_A7=b0122`。

## 來源判讀

- 來源檔優先於既有 payload；使用者若指定多個來源檔，要全部重讀，不可只用先前草稿。
- 兒家/保育/生輔/社工/行政班表：只要格內有文字，就以文字為準，不可被底色覆蓋。
- 空白紅底才視為休假；空白藍底才視為特休。
- `男X/女X` 後面若有明確時間，以時間為準；找不到短碼時標記 `ba000` 或待人工確認，不可硬套舊 `b0001`。
- 凡來源班表有明確上下班時段，但震旦 live `WrokScheduleClassInfo` 找不到相符的新班別代號時，一律使用 `ba000` 多段班處理。例：張宜芳 2026-05-01 來源 `09-13/17-22`，無固定 B 系列班別可對應，應在月檢視先設 `ba000`，再到日檢視寫入 `09:00-13:00`、`17:00-22:00`。
- 少家 docx 中 `○/◎/●/▽`、`公`、`員`、`必休`、`下休`、`14-22` 這類項目不是一般工作班短碼；先排除一般班別匯入，另走休假或 `ba000` 流程。
- `必休` 應視為 `休息日`，不是一般備註。

## 批次寫入流程

1. 先把來源轉成 Aurora payload。每組建議使用：
   - `groupKey`: `YYYYMMDD_CODE`
   - `date`: `YYYYMMDD`
   - `mode`: `shift`、`rest`、`holiday` 或 `leave`
   - `shiftCode`/`assignmentCode`: 完整短碼，如 `B_C5`
   - `employees`: `empno` 與震旦 label
2. 登入後開啟 `HRHB007S00.aspx`，設定目標月份，呼叫週期推斷；2026-05-01 到 2026-05-06 已驗證週期為 `n473`，文字為 `2026/04/09~2026/05/06`。
3. 從 `vm.DropDownListEmpno` 以姓名比對員工；對不到的人先略過，不要猜員編。
4. 一次載入該批員工，使用 Angular 方式：
   - `vm.query.UserSelectUser = empnos`
   - `WorkScheduleOrgCtrl.SetUser(empnos)`
   - `vm.query.GroupByCycle = cycle`
   - `_GetTableRow()`
5. 每組依同一日期與同一班別分組寫入。一般工作班先解析短碼成內部 `sec`，再設定 `vm.controller.HoliDayClass = true` 與 `SelDutyClass = resolvedSec` 後呼叫 `_SetClass(...)`。
6. 休息日/例假不可用班別下拉猜，應切休假模式：`HoliDayClass = false`，休息日 `kd=4`，例假 `kd=0`。
7. 多段班流程：月檢視先把該格設定為 `ba000` 並保存工作日狀態，接著呼叫 `GoToDayMode()`，在 `vm.Day.Rows` 對該員工該日期設定 `WorkRanges`、`DutyClass='ba000'`、`Kd='1'`、`HoursSum`，再存檔。
8. 每組存檔後重新載入週期資料並驗證；保留截圖。

## 已驗證成果

- 兒家保育/生輔：15 組、35 筆，全部 `synced`。
- 兒家社工心輔：13 組、24 筆，全部 `synced`。
- 少家：30 組、63 筆，全部 `synced`。
- 兒家舊碼轉新碼：23 組、36 格，全部 `synced`，並清查 `b0001-b0040` 舊碼殘留。
- 基金會 5/1-5/6：先補建 `A_A1`、`A_A6`、`A_A7`，再匯入/修正 60 筆；最終 live audit `desired_count=60`、`mismatch_count=0`。
- 基金會 5/7-6/3：使用 Google Sheet `基金會假表 / 2026.5.7~6.3`、群組 `6 - 基金會`、週期 `n474`（`2026/05/07~2026/06/03`）批次更新 17 人共 476 格；最終 `finalMismatchCount=0`。已納入謝秀桃「有上班即兒早代理，若同日午晚值則 A3」規則。結果檔：`artifacts/foundation_20260507_0603_apply_all_result.json`。
- 兒家 5/7-6/3：使用 Google Sheet `兒家-保育/生輔股輪值表.xlsx` 與 `社工心輔輪值.xlsx`、分頁 `11557-63`、群組 `1 - 兒家教保組`、週期 `n474` 批次更新 17 人共 476 格；最終 `mismatches=0`。內容含 304 筆班別、71 筆例假、49 筆休息日、27 筆請假、25 筆 `ba000` 多段班。結果檔：`artifacts/erjia_20260507_0603_apply_result.json`。

## 2026-05 兒家 5/7-6/3 實戰補充

- 來源：Google Sheet `兒家-保育/生輔股輪值表.xlsx` 與 `社工心輔輪值.xlsx`，目標分頁 `11557-63`，日期 `2026/05/07~2026/06/03`。
- 週期：`n474`，文字 `2026/05/07~2026/06/03`。
- 目標群組：兒家保育/生輔與社工心輔這批人都應用 `1 - 兒家教保組` 載入。`3 - 兒家-行政社工` 只載入 5 位，會漏王淨惠與陳佳怡；若照來源表逐人寫入，先用群組 live audit 確認目標員工都在 `TableRowsDetail`。
- 來源合併：同一員工同日若兩份表衝突，這次採社工心輔表覆蓋保育/生輔表。已驗證衝突為陳亮寧 `2026/05/14`、`2026/05/19`、`2026/05/22`，社工表 `B_C6 現場班14-22` 覆蓋保育表 `女二/女三14-22` 的 `ba000` 判讀。
- 月格從 `cancel / kd=4 / 取消` 初始狀態寫一般班別時，`_SetClass(...)` 會更新前端格子，但必須逐格等待目標狀態，例如工作班等待 `cell.sec === resolved.sec && cell.kd === '1' && HdSec 空白`，例假等待 `kd === '0'`，休息日等待 `kd === '4'`，請假等待 `HdSec === leaveCode`。若不等待，結果可能只成功保存 `ba000`，一般格回讀仍是 `取消`。
- 存檔監聽：完整月表存檔應看見 `api/HRHB007S00/SaveWorkCalendar`；`ba000` 日模式存檔看見 `api/WorkScheduleMulti/Save`。若結果檔只有 `WorkScheduleMulti/Save`，通常代表一般月表沒有真正存到。
- `#btnSave` 存檔事件掛在 jQuery click handler，不是 Angular `ng-click`。自動化時選可見 `#btnSave` 並用 `window.jQuery(button).trigger('click')` 較穩定。
- `ba000` 流程仍需逐員工處理：先在月檢視把該員工所有多段日期種成 `ba000` 並等待成功，再 `GoToDayMode()` 寫 `WorkRanges`、`DutyClass='ba000'`、`Kd='1'`、`HoursSum`，存檔後 reload 驗證。

## 驗證方式

- live audit 必須從震旦頁面重新讀：
  - `vm.DropDownListEmpno`
  - `vm.WrokScheduleClassInfo`
  - `vm.TableRowsDetail[].DaysInfo`
- 對一般工作班，驗證條件：
  - `kd == '1'`
  - `HdSec` 空白
  - `NameShort == requestedShiftCode` 或 `sec == resolvedShiftCode`
- 對休息日/例假，驗證 `kd` 與 `HdSec`，不要只看畫面文字。
- 如果某格回存後變成 `cancel / kd=4 / 取消`，且同日期其他人正常，先查該格 `DaysInfo.Dpt` 與 `manpower`。空值通常代表人事主檔或部門生效日問題，不要硬改班表規則。

## 常用結果檔

- `artifacts/erjia_20260501_0506_ready_sync_result.json`
- `artifacts/erjia_social_20260501_0506_ready_sync_result.json`
- `artifacts/shaojia_20260501_0506_ready_sync_result.json`
- `artifacts/foundation_20260501_0506_live_audit_final.json`
- 驗證截圖通常放在 `artifacts/screenshots/...`
