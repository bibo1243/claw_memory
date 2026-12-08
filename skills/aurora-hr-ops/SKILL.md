---
name: aurora-hr-ops
description: >-
  Use this when / 當：用於這個環境中的所有 Aurora/震旦 HR 作業。包含教學卡、LINE/App
  行動帳號、人事/權限/出勤/薪資/保險線上課程知識、HRHB007S00 排班、HRHB010
  班別設定停用、各機構班別代號、基金會/兒家/少家/諮商所班表轉換、Aurora 匯入 payload、回讀驗證與除錯問題歸檔。
---
# Aurora HR 作業


> **Grok Bot / 共用 box 知識位置**：完整 references 與 scripts 在 `/workspace/hr-knowledge/aurora-skills-real/skills-real/aurora-hr-ops/`。 執行 live 作業前請先 Read 對應 references；勿把帳密寫入 skill。

這個 skill 是震旦/Aurora 系統的唯一主入口。舊的 `aurora-hr-schedule-operator`、`aurora-hr-online-ops-2026`、`foundation-schedule-leave-import` 只保留相容轉址，實際規則與參考檔都集中在這裡。

這個 skill 主要處理七類重複性工作：

1. Aurora/震旦 HR 頁面與簽核流程的教學卡。
2. 在已驗證的管理頁面上處理員工 LINE/App 行動帳號。
3. 在已驗證的 `HRHB007S00.aspx` 頁面進行排班，包含週期排班、群組批次排班、休假編排、單日班別變更與單日 `ba000` 多段班編輯。
4. 在 `HRHB010S10.aspx` / `HRHB010S00.aspx` 管理班別設定，包含停用舊班別與確認 live 班別清單。
5. 從 Google Sheet 假表、Excel、Word/docx 來源轉換基金會、兒家、少家、諮商所班表與 Aurora 匯入 payload。
6. 查詢 2025-09-17 到 2026-03-23 線上課程整理的人事、權限、出勤、薪資、保險與 LINE/App 操作規則。
7. 處理震旦 HR 除錯 debug 對話，並在需要歸檔時寫入「震旦人資系統問題排除進度表」資料庫。

請先閱讀：

- [references/repo_workflows.md](references/repo_workflows.md)
- [references/work_scheduling.md](references/work_scheduling.md)
- [references/single-day-shift-assignment.md](references/single-day-shift-assignment.md)
- [references/shift_code_prefixes_v6_20260423.md](references/shift_code_prefixes_v6_20260423.md)
- [references/verified_schedule_import_20260428.md](references/verified_schedule_import_20260428.md)
- [references/online_course_deltas_2026.md](references/online_course_deltas_2026.md)
- [references/foundation_schedule/rules.md](references/foundation_schedule/rules.md)
- [references/foundation_schedule/foundation-shift-codes.md](references/foundation_schedule/foundation-shift-codes.md)
- [references/online_ops_2026/course_index.md](references/online_ops_2026/course_index.md)

前 3 份文件分別整理了這個 repo 的固定路徑、排班規則，以及單日班別變更的固定流程。
`shift_code_prefixes_v6_20260423.md` 是新班表代號對照；`verified_schedule_import_20260428.md` 是 2026-04-28 已驗證的大批量排班實戰流程。
`online_course_deltas_2026.md` 只收錄相對於原 skill 額外補上的 2025-09-17 到 2026-03-23 線上課程知識，不覆蓋既有已驗證腳本與流程。
`foundation_schedule/` 收基金會假表與行政組班表轉換規則；`online_ops_2026/` 收完整線上課程分章參考。

## 教學卡

- 以使用者指定的來源事實為準：Word、既有截圖與本機 markdown 匯出檔。
- 在這個 repo 中，先檢查以下來源：
  - 使用者提供的 Word/docx 附件
  - `系統導航樹狀圖`
  - `output/INDEX.md` 與相關 markdown 匯出檔
  - 如果有，先看現有的根目錄腳本
- 設計教學卡前，務必把每一步對應到實際 Aurora 畫面。
- 優先使用真實系統截圖，不要只用很小的參考縮圖。
- 如果使用者要 Word 輸出，就建立 `.docx` 版本，並保留較大的截圖。
- 如果使用者不要「如圖」或參考縮圖條帶，就拿掉裝飾性的縮圖區塊，只保留流程內容與實際截圖。
- 如果截圖太糊，就用更大的視窗重新擷取，或改用原始匯出的圖片，不要把很多小圖硬縮成一條。

## 重用既有腳本

在 `本機 elearning_scraper 專案（範例；以實際工作目錄為準）` 內作業時，如果已驗證過的腳本符合需求，優先重用 repo 根目錄的腳本：

- `make_teaching_cards.py`
- `make_line_signing_guide.py`
- `aoacloud_capture.py`
- `apply_schedule_liu_202603.py`
- `scripts/apply_single_day_shift.py`
- `scripts/run_single_day_shift.sh`

請搭配參考檔，使用這個 repo 裡已經證實有用的本機文件路徑。

## LINE 帳號管理

- 已驗證的管理頁面：`共用設定 > 權限管理 > 員工行動裝置帳號設定`
- 這個租戶的已驗證網址樣式：`AUAU002S00.aspx`
- 請使用可見的 DataTables 搜尋欄位 `input[type="search"][aria-controls="DataTables_Table_0"]`
- 不要用像 `MainContent_OrgCtrl_txtEmp` 這類隱藏欄位做列查找
- `enable-line` 代表勾選該列綁定 `GetPeople.IsLine` 的核取方塊並存檔
- `unbind-line` 代表先點綠色 `取消註冊`，再按頁面跳窗的 `確定`，接著按成功視窗的 `OK`，最後重新整理並驗證
- 開啟 LINE 權限不等於完成 LINE 綁定；權限開啟後，員工仍需在 `震旦HR系統` 對話中完成 LINE 端登入/綁定

若要穩定執行，請使用 [scripts/mobile_account_admin.py](scripts/mobile_account_admin.py)。

## 排班作業

- 這個租戶已驗證的頁面網址：`https://erp3.aoacloud.com.tw/HR/HRHB007S00.aspx`
- 使用者提到排班設定、週期排班、4 週彈性排班或 `ba000` 多段班時，請參考 [references/work_scheduling.md](references/work_scheduling.md)。
- 使用者提到各機構班別代號、基金會/兒家/少家/諮商所排班或來源班表內的 `A1`/`C1`/`D1` 等代號時，先參考 [references/shift_code_prefixes_v6_20260423.md](references/shift_code_prefixes_v6_20260423.md)。震旦系統代碼必須加機構前綴：基金會 `A_`、兒少之家 `B_`、少年家園 `C_`、諮商所 `D_`，例如基金會 `A1` 寫成 `A_A1`。
- 使用者要求「排班到震旦系統」、匯入多位員工班表、或修正已匯入班表時，先參考 [references/verified_schedule_import_20260428.md](references/verified_schedule_import_20260428.md)。優先用 `aurora-schedule-dashboard/server/sync_schedule_entries_to_aurora.py` 的分組寫入與回讀驗證流程；班別短碼如 `B_C5`、`C_A3`、`A_A1` 必須先在 live `WrokScheduleClassInfo` 中解析成內部 `sec` 後再比對。
- 兒家 2026/05/07~2026/06/03 週期已驗證為 `n474`。這批兒家保育/生輔與社工心輔資料都可用群組 `1 - 兒家教保組` 載入；`3 - 兒家-行政社工` 只載入部分社工，會漏掉王淨惠、陳佳怡等人，不可只靠該群組。
- 已驗證的 4 週排班請使用週期模式，不要假設一般月檢視一定能通過這些員工的法定休息驗證。
- 月格批次作業時，優先一次載入整批員工，依班別分組點選，最後一次存檔，不要每一格都存。
- 月格從 `cancel / 取消` 改成一般班別時，呼叫 `_SetClass(...)` 後必須逐格等待 `cell.sec`、`cell.kd`、`HdSec` 變成目標狀態；若不等待就存檔，容易只成功送出 `ba000` 的 `WorkScheduleMulti/Save`，一般月表格仍回讀成 `取消`。
- 單日班別變更時，先用 `apply_single_day_shift.py` 的固定流程，再回讀驗證，不要自己臨時拼 JS。
- 兒家班表對照時，先把來源檔當真值，再決定要匯入 `班別`、`休假`、`例假`、`休息日` 或 `ba000`。
- 若是兒家/保育/生輔股或社工/行政班表，先把來源檔當成真值：只有「空白的紅底」才視為休假，只有「空白的藍底」才視為特休；只要格內有文字，就以文字內容優先，不可被顏色覆蓋。
- 若來源文字同時包含 `男X/女X` 與明確時間，必須以時間為準；時間找不到對應代碼時，先記 `ba000`，不要硬套成 `b0001`。
- 凡來源班表有明確上下班時段，但震旦 live 班別清單沒有相符的新班別代號時，一律使用 `ba000` 多段班處理；不要硬套近似班別，也不要回退舊班別。
- 兒家四週排班若沒有特別指定，優先補成 `4 天休息日 + 4 天例假`，並依勞基法的間隔要求分散配置。
- 需要一次排很多人時，可用群組方式把同一單位整批載入，再按班別批次點格，最後只按一次存檔。
- 基金會/行政組假表的特殊列要保留可稽核來源：`兒早代理`、`午晚值`、`夕值` 這類每日底下的值班列，不等同員工自己的休假格。若員工個人格空白但被特殊列指定，匯入明細必須寫出是哪一列指定；若同日被判成 `A_A3`，要能回查是否確實同時出現在 `兒早代理` 與 `午晚值`。曾發生王芊蓉 2026/05/07 個人格空白，因特殊列判斷成「兒早代理列與午晚值列同日指定」而排成 `A_A3`，App 顯示 07:00 上班；事後使用者確認早上沒有代理，這類情境需回原圖/Google Sheet 特殊列核對，不可只相信已轉出的代號矩陣。
- 若是單日多段班編輯，先把目標日期轉成 `ba000`，再用 `GoToDayMode()` 切到日模式，然後更新 `vm.Day.Rows`。
- `#btnSave` 的有效存檔事件是 jQuery click handler，會依 `ScheduleType` 呼叫 `monthSave(...)` 或 `daySave(...)`。自動化時優先找可見的 `#btnSave` 並用 `window.jQuery(button).trigger('click')`；不要只用隱藏或重複 id 的 DOM button 狀態判斷。
- 日模式中已驗證的列查找方式是 `Name` 或 `Empno`，不是 `EmpnoName`。

若要穩定執行，請使用 [scripts/work_schedule_admin.py](scripts/work_schedule_admin.py)。

## 班別設定

- 班別設定清單頁：`https://erp3.aoacloud.com.tw/HR/HRHB010S10.aspx`
- 班別設定維護頁：`https://erp3.aoacloud.com.tw/HR/HRHB010S00.aspx`
- 排班班別使用 `scategory=b`；處理 `B0001` 到 `B0040`、`B_A3`、`B_A4` 這類舊班別停用時，先確認是否已有對應的新式前綴班別，例如兒少之家 `B_xxx`、少年家園 `C_xxx`。
- 停用班別前，排班資料要先改到正確的新式班別；不要只停用舊班別，留下排班引用舊代號。
- 清單頁可用 DataTables 搜尋班別代號，進入維護頁後勾選停用欄位 `MainContent_ChStopdt` 並按 `MainContent_btnSave`。
- 存檔後要重新載入維護頁或 live `WrokScheduleClassInfo` 驗證停用狀態；不要只信前端勾選狀態。
- 若使用者指定「少家 B0001-B0040 停用但轉到 C_xxx」，先以來源班表和 live 班別名稱比對，將原先 `B0001-B0040` 對應到少年家園 `C_` 班別，再做停用。

## 基金會假表與行政組班表

- 使用者提到 Google Sheet「基金會假表」、行政組班表、午晚值、福利社班、膳務股廚師、或要產生 `A_A1` 這類震旦代碼時，先讀 [references/foundation_schedule/rules.md](references/foundation_schedule/rules.md)。
- 基金會班別必須使用 `A_<班別代號>` 格式，例如常日班是 `A_A1`。
- Aurora/震旦排班更新時，休假、例假、休息日也要帶正確的 A_xx 底班；不要留下 `基金會常日班`、`早午餐膳務`、`晚餐膳務` 這類舊名稱。
- 廚師的休假與請假底班要保留廚師班別：熊小蓮用 `A_C1`，劉春燕用 `A_C3`。

## 線上課程知識

- 需要找 Aurora HR 的最新操作路徑、欄位邏輯、前置條件、報表或 QA 規則時，先讀 [references/online_ops_2026/course_index.md](references/online_ops_2026/course_index.md)。
- 人事、角色、權限、帳號、異動、Excel 匯入： [references/online_ops_2026/personnel_permissions.md](references/online_ops_2026/personnel_permissions.md)
- 出勤、假卡、排班、四週變形、多段班、國定假日： [references/online_ops_2026/attendance_scheduling.md](references/online_ops_2026/attendance_scheduling.md)
- LINE/App 綁定、通知、切換帳號、解除註冊： [references/online_ops_2026/line_mobile_accounts.md](references/online_ops_2026/line_mobile_accounts.md)
- 薪資、保險、保費差額、津貼扣款、銀行帳號： [references/online_ops_2026/payroll_insurance.md](references/online_ops_2026/payroll_insurance.md)
- 這批課程筆記可用於找路徑與整理 SOP；涉及薪資、保費、權限或批次匯入時，仍要用 live 畫面或系統模板驗證。

## 除錯 debug 與問題歸檔

- 使用者提到「震旦系統除錯」、「debug」、「幫我查」、「為什麼」、「可以怎麼做」、「報表沒有吃到最新的」、「歸檔到震旦人資系統問題排除進度表」等情境時，視為 Aurora HR debug 對話。
- Debug 時先把使用者提供的截圖、報表、App 畫面、操作紀錄與時間序列整理清楚；不要先假設一定是員工未打卡、主管未存檔或使用者操作錯誤。
- 對出勤/排班問題，至少整理以下欄位：員工姓名與員編、部門、異常日期、原排班、調整後排班、App 打卡紀錄、Web 報表結果、已執行操作、目前差異、初步判斷、要問震旦的具體問題。
- 若使用者要求「歸檔」、「整理到資料庫」、「加入進度表」，或一個 debug 對話已形成可追蹤案件，需寫入網站資料庫「震旦人資系統問題排除進度表」。
- 資料庫網址：`https://repair-website-20251213-v2.web.app/hr-system-issues/`
- 專案路徑：`本機 repair-website 專案（範例；以實際工作目錄為準）`
- Firestore collection：`artifacts/repair-website-20251213-v2/public/data/hr_system_issues`
- 歸檔欄位需包含：`title` 主題、`reason` 概述/事由、`auroraContent` 需要給震旦系統的內容、`conversationMd` 完整處理對話 Markdown、`status` 進度、`proposedDate` 提案日期、`completedDate` 完成日期、`markdownPath` Markdown 檔路徑。
- 進度狀態只能使用：`待處理`、`處理中`、`待震旦回覆`、`人資與震旦提問`、`需內部進行調整`、`人資導入會議須進行討論`、`完處理完成`。
- 預設狀態規則：若已整理出要交給震旦確認的具體問題，設為 `待震旦回覆`；若仍在內部查證，設為 `處理中`；若只是先收案尚未分析，設為 `待處理`。
- 歸檔前要將「需要給震旦系統的內容」寫成可直接貼給廠商的版本：具體、可查、含日期時間與畫面差異，不要只寫「報表怪怪的」。
- 完整 Markdown 要保留使用者提供的關鍵觀察與我們的處理判斷；截圖無法直接寫入 Markdown 時，用文字描述截圖中可見事實。
- 歸檔後要回覆使用者資料庫網址與案件主題，並說明目前狀態。

## 驗證

- 每次管理操作後，都要重新整理頁面並再次搜尋員工
- `enable-line` 後，要驗證 LINE 核取方塊仍維持勾選，且綠色 `取消註冊` 有出現
- `unbind-line` 後，要驗證成功視窗有出現，且重新整理後 `取消註冊` 不再顯示
- 每次存檔後排班，都要重新整理並從頁面資料驗證已保存的週期/日資料，不要只看草稿狀態
- 若結果會拿來做教學或給使用者確認，請保留截圖

## 敏感資料

- 不要擷取或揭露密碼、身分證字號或其他敏感識別資料
- 這個 skill 只限於頁面導覽、權限狀態、綁定狀態、截圖、教學卡製作，以及使用者明確要求的排班作業
