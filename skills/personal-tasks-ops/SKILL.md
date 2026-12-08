---
name: personal-tasks-ops
description: "操作個人任務管理網站的作業指引：透過 personal-tasks MCP 工具查詢、新增、修改、排程、刪除任務的意圖對應、回應格式與安全規則。"
version: 1.0.0
---

# 個人任務操作（personal-tasks Ops）

當使用者要操作他的個人任務網站（tkcy.web.app/personal-tasks）：查行程、加任務、改狀態、排重複事項、管專案標籤等，用本指引。

連線／授權問題見技能 `personal-tasks-mcp`；分享名單缺人排查見 `references/share-directory.md`。

## 工具位置
- MCP 名稱 `personal-tasks`，工具前綴 `mcp_personal_tasks_*`（新 session 才載入；共 60 個）
- 授權帳號：李冠葦 bibo1243@gmail.com

## 回應格式坑（重要）
MCP 結果是**雙層 JSON**：外層 `result.content[0].text` 是字串，內容才是真正的 JSON，需要 `json.loads` 兩次。

## 意圖 → 工具對照
| 使用者想… | 用 |
|---|---|
| 查今天／某天的行程 | `query_agenda`（會展開重複系列 occurrence） |
| 查任務清單／關鍵字搜尋 | `query_tasks`（分頁穩定不漏資料）；簡單列表可用 `list_tasks` |
| 看單一任務完整內容 | `get_task_details`（樹狀、分享、附件、清單都在這）；摘要用 `get_task` |
| 看多階層結構 | `get_task_tree` |
| 新增任務 | `create_task`（只能建在收件匣）＋需要排程時接 `add_schedule_set` |
| 修改任務內容 | `update_task`（標題、備註、狀態、優先度、專案、標籤） |
| 完成任務 | `batch_update_tasks` 改 status（可批次 100 筆） |
| 排日期／時間／重複 | 先 `parse_schedule_text` 解析自然語言（只回候選不寫入）→ `add_schedule_set` 寫入 |
| 只改重複事的某一天 | `mutate_schedule_occurrence`（僅本次／此次及以後／整個系列） |
| 任務搬家（父子階層） | `move_task`（防循環，子樹一起走） |
| 視圖內排序 | `reorder_task_in_view`（不改樹狀階層） |
| 專案／標籤 | `create_taxonomy_item` / `update_taxonomy_item` / `delete_taxonomy_item`；專案內分類 bar 用 `*_project_bar` |
| 看現有專案／標籤與使用數 | `list_views`（`tags[]`/`projects[]` 含 `id`、`parentId`、`count`） |
| 查某標籤下的任務 | `query_tasks`（`view: "tag"` + `view_name`） |
| 標籤掛階層（歸到父標籤下） | `update_taxonomy_item`（`parent_id` = 父標籤的 id） |
| 檢核清單 | `add_checklist_item` / `update_checklist_item` / `delete_checklist_item`；升格成獨立任務用 `convert_checklist_item_to_task` |
| 分享給同仁 | `list_share_candidates` 查可分享帳號 → `set_task_members`（負責人／共同編輯／唯讀） |
| 刪除 | 一般刪除用 `move_task_to_trash`（可復原）；`restore_task` 撿回 |

## 排程報導的唯讀查詢
排程報導需要跨來源增量查詢、MCP stdio proxy 的 JSON-RPC 範例，以及 Gmail／Calendar／新聞 fallback 的實作細節，請參考 `references/cron-readonly-query.md`；跨來源 cutoff、去重、Apple Notes 日期查詢與交付前閘門的實作清單見 `references/scheduled-report-source-reconciliation.md`。重點是先以 `tools/list` 確認 schema，再以 `query_tasks` 查詢；對任務的 `createdAt`／`updatedAt` 與 `schedulingV2.nextOccurrenceAt` 做精確時間篩選，並避免輸出附件 URL、會議密碼或個資。**務必遵守 `tools/list` 回傳的 `limit.maximum`（目前為 100）；不要直接傳入 500 等超限值，否則可能得到空結果而非清楚的驗證錯誤。**

### 跨來源排程報告的完成性閘門
- 這類報告有多個獨立資料源時，先完成所有必要的唯讀查詢並把原始結果落到暫存 JSON，再開始撰寫摘要；不要因其中一個來源已完成就提前交付。
- 個人任務查詢至少要取得 `query_tasks(view="all", limit<=100)` 的完整分頁結果，並另外查 `query_agenda` 覆核即將到期／近期 occurrence；若查詢尚未執行或被工具限制中斷，應明確標示「尚未完成查詢」，不可寫成「沒有任務」或把前次結果當成目前狀態。
- 撰寫前逐項核對報告要求（郵件、行事曆、筆記／錄音、任務、新聞、兩天前提醒）是否都有本次工具證據；對未完成的項目只報告實際限制，不要用未驗證的推測補齊。
- `tools/list` 的 schema 探索與正式資料查詢可共用同一個 proxy session；建立小型可重跑腳本一次完成 initialize、分頁、agenda 覆核與落檔，降低多次人工工具呼叫造成的截斷風險。

### 增量報導的任務去重判定
- 先將上一份成功報告中已列出的任務，以 task ID（優先）或「標題＋日期時間」建立基準；本次只報告新增任務，或實際發生狀態、截止／排程時間、標題、備註等內容變更的任務。
- 不要把同步／資源重整造成的 `updatedAt` 變動直接當成內容變更。若 `updatedAt` 更新但使用者可見欄位沒有變化，視為未變更，不要重複報告。
- 「即將到期」應以 `schedulingV2.nextOccurrenceAt` 的實際 Asia/Taipei 時間判斷，排除 `done`、`completed`、`cancelled` 與刪除項目；同時可列出本次首次進入準備窗口的任務，即使其建立時間早於本次增量起點。
- 若目前 `schedulingV2.nextOccurrenceAt` 與上次已交付報告中的時間不同，即使 `list_task_events` 只有 generic `updated` 或沒有列出排程變更，也要把「可見的截止／排程時間漂移」視為實質異動，並以目前任務資料為準回報新舊時間；事件歷史只能協助判斷原因，不能推翻可見欄位的差異。
- 產出增量報導前，應同時做兩種比較：先以穩定 task ID 對上次 Response 去重，再比較目前可見欄位（標題、狀態、備註、排程）；不要因事件歷史缺少明確 diff 就漏報使用者實際會看到的時間變更。
- `query_tasks(view: "all")` 的 `nextOccurrenceAt` 實務上可能混用 ISO 8601 字串（含 `Z`）與 epoch milliseconds；先正規化成帶時區的 `datetime`，再依任務 `schedulingV2.timeZone` 轉成台北時間。長筆記與完整排程物件應先落檔、只印出候選任務的精簡欄位，避免終端輸出截斷導致錯過截止日。
- 若同一時段出現相近標題（例如「跟某人…」與「和某人…」），報導時可標示疑似重複並建議確認；不要未經指示直接合併、刪除或改動任務。對測試任務或明顯非工作項目，從工作報導中排除，但不要因此宣稱任務系統沒有資料。
- `updatedAt` 在資源排序、附件或同步過程中可能變動而不代表使用者可見內容變更；先查 `list_task_events`，若只有 generic `updated` 且標題、狀態、備註與排程未變，應抑制重複回報。相反地，若目前可見排程時間與上次報告不同，即使事件紀錄沒有欄位 diff，也要回報時間漂移。
- 對狀態異動，至少保留最近兩筆事件的順序與時間：`completed` 後緊接 `status_changed` 回到未開始／未完成，代表任務重新開啟，是實質可行動變更，不可被目前的 `updatedAt` 或 generic `updated` 淡化。若新任務的 occurrence 已經早於目前時間，也仍要報為「新增但已逾期」，不要因過期而當成無近期資料。
- 錄音筆記可能已被匯入任務系統的 `notes`，即使 AI Note `fileList` 查詢沒有新增檔案；對 `recorder_audio` 且 `createdAt` 落在增量範圍內的任務，應依來源 note URL／note ID 去重，摘要其「智能总结」及「待办事项」，並把明確待辦納入報告。

### 任務報導的即將到期與重複辨識
- `query_agenda` 是目前排程 occurrence 的覆核來源；同一個工作可能因重複建立或歷史匯入而以不同 task ID、近似標題同時出現。先依 task ID 保留原始紀錄，再以日期、時間區間與標題判斷「疑似重複」，不可直接合併、刪除或宣稱是同一任務。
- 報告「即將到期」時，將目前時間以前的 pending occurrence 標為「已逾時／待確認」，將未來 7 天內的 occurrence 標為「即將到期」；不要把所有歷史過期任務混成一長串，也不要因舊任務未完成就宣稱任務系統沒有近期任務。
- `query_tasks(view="all")` 的新增／修改候選必須與 `query_agenda` 的近期 occurrence 交叉核對；新建但沒有排程的 inbox 任務仍是增量資料，不能因 `nextOccurrenceAt` 缺失而漏報。對明顯「測試」任務可從工作摘要排除，但須保留增量查詢已完成的證據。

## Get筆記匯入規則
- 以 Get筆記 `created_at` 的日期與時間建立 `Asia/Taipei` 排程；預設為 30 分鐘的**非整日**區塊，`time.startMinute` 不可為 `null`。若使用者另有指定時長，依指定值。
- 備註固定包含：來源時間與類型、**繁體中文摘要**、`## Get筆記完整內容`、來源 `content` 原文（不截斷）、原筆記分享連結。
- 摘要維持繁體中文介面用語；完整原文則保留來源語言與內容忠實度。保留來源 Markdown、清單與圖片連結，不要只放摘要。以來源時間／note ID／分享網址做去重，避免重複建立。
- 批次完成後用 `query_tasks` 驗證全文標記與排程，再用 `query_agenda` 確認 `allDay: false`、開始時間與時長。

## 標籤整理（tag taxonomy）
- `update_task`／`batch_update_tasks` 的 `tags` 是**整串取代**：要「原有標籤 + 新標籤」一起傳（去重後給完整清單），只傳新標籤會把舊的全部洗掉。
- 讓任務出現在父標籤視圖 ＝ 直接幫任務加父標籤；讓網站標籤樹呈現階層 ＝ 用 `update_taxonomy_item` 把子標籤的 `parent_id` 指向父標籤。兩件事互不包含，整理時都要做。
- 批次掛標籤：跳過 `status=cancelled`，每筆帶 `client_mutation_id`（例 `tagorg-<id前8>-<epoch>`）便於重送去重。
- 收尾驗證：`query_tasks`（tag 視圖）核對筆數、再 `list_views` 核對 `parentId`。

## MCP 工具未載入時的替代路徑（stdio proxy 直呼）
session 沒有 `mcp_personal_tasks_*` 工具時，不必等重開 session：用 `terminal` 對 `~/.hermes/scripts/pt_mcp_stdio_proxy.py` 直接餵 JSON-RPC（`initialize` → `notifications/initialized` → `tools/call`）。
- 優先用現成腳本 `scripts/pt_rpc.py`（子命令：`views`／`tasks`／`tagview`／`addtag`／`setparent`）。
- proxy stdout 會混入「token refreshed」等非 JSON 行：要逐行讀、以請求 `id` 配對取回應，勿假設首行即結果。
- **Proxy/app endpoint mismatch handling:** verify the live `/personal-tasks/` shell and its `app.js`-advertised MCP origin before using a cached proxy. If the root vanity URL is 404 but the `/personal-tasks/` shell is 200, that is only a routing distinction. If the authenticated MCP initialize/direct probe still returns 404 despite matching the live advertised origin, classify the task source as **unverified backend availability**, not as an empty task list. Do not repeatedly retry schema discovery or substitute Google Tasks. In unattended reports, a proxy run may also emit token-refresh warnings and return a null/empty `tools/list` result before `query_tasks`/`query_agenda` fail; treat that combination as the same unverified-backend state, explicitly report that the task list could not be verified, and never convert it into “沒有即將到期任務.” A logged-in browser UI is a valid fallback only when the task page is already available (or can be reached in one bounded navigation); inspect visible dates/counts read-only, and otherwise preserve the unverified status for the report. **For this AMS deployment, a direct navigation to `tkcy-personal-tasks.web.app/personal-tasks/` may resolve to the AMS hub or a shell rather than the authenticated task view. Prefer one bounded fallback through the logged-in AMS hub: click the visible `個人任務管理系統` link, wait for the task view to render, then capture the displayed inbox/incomplete counts and selected date. Treat those visible counts as `browser-verified` evidence only; do not infer completeness beyond the rendered view, and never click completion, edit, delete, sync, or install controls.**
- 長輸出導到檔案再用 python 解析；不要 pipe 給 `head`／`tail -c` 截斷（proxy 會 BrokenPipeError 噴 traceback）。
- 多步驟操作寫暫存 .py 到 /tmp 再以 `terminal` 執行，不要塞成一行超人指令。

- 若任務網站採前端子路徑部署，需分開驗證使用者提供的根網域與實際工作頁：根路徑可能回 404，但 `/personal-tasks` 的 JavaScript 應用頁仍可正常回 200；只要已透過已授權 MCP 取得任務資料，將 MCP 查詢視為任務內容的權威來源，並把路由狀態簡短註記，不要把根路徑 404 誤判為任務資料不存在。

## 前端程式碼分析（功能盤點／找實作位置）

要回答「這個 app 有哪些功能」或定位前端實作時，先讀 `references/app-feature-map.md`：含 2026-09 線上版完整功能地圖、模組→功能對照表、資訊架構與 grep 錨點。關鍵陷阱：本地快照（repair-website/public、q-villa-deploy）已過時，動手前先以 md5 比對線上 app.js；7 萬行 app.js 用「grep 中文字串→sed 讀區段」分析；拆給子代理掃描才不會撞 600s timeout。

## 網站功能盤點／原始碼審查（live 為準）
- 盤點功能、核對行為一律以**線上原始碼**為權威：線上版持續更新，本地快照常落後（2026-09-06 實測：live `app.js` 約 3.1MB／7 萬行，本地 `~/repair-website/q-villa-deploy/personal-tasks` 只有 1.6MB，md5 不同）。任何本地副本先比對 hash 再決定可不可信。
- 完整抓取與結構定位步驟見 `references/live-source-inventory.md`（基底網址行為、用 import 語句列模組清單、renderModal／QUICK_VIEWS／renderSharedSettingsContent 等結構錨點、7 萬行拆 3 個子代理的分工法）。

## 分享名單資格（網站看不到某帳號時）
- MCP `list_share_candidates` 回**未過濾**名單；網站分享選單會再排除 uid 為 `user-<數字>` 的本機合成管理員帳號（source `system_admin`）與 `@local.invalid` email。「MCP 查得到」不代表「網站分享選單看得到」。
- 前端資格規則在 `shared/performance-membership.js`（`buildEligibleShareUsers`／`normalizeDeliverableAdmin`），資料來源 Firestore `users`＋`user_bindings`（app.js `ensureShareDirectoryLoaded`）。該檔在網站 `/shared/` 子路徑，只 grep app.js 找不到——要從 index.html 的 `<script src>` 清單找跨路徑模組。
- 診斷順序：MCP 查該 email 的 uid/source → uid 是 `user-數字`＝合成帳號（無 Google 登入身份）→ 解法是請對方用 Google 帳號登入員工績效考核系統一次，產生 `user_bindings` 後即出現在分享名單（標籤「績效 Google 已註冊」）。分享給合成帳號無意義（對方無法登入）。
- 分享 UI 無手動輸入 email 的備援，只能從名單選。案例細節：`references/share-candidates-eligibility.md`

## 分享名單（share directory）缺人排查
- 網站分享名單由 Firestore `users`（僅 role=admin）∪ `user_bindings` 組成，經線上 `shared/performance-membership.js` 過濾：排除 `user-數字` 合成 uid、`@local.invalid` email、isTestMode。
- MCP `list_share_candidates` **未套**此過濾 → MCP 查得到 ≠ 網站分享視窗看得到；遇到「名單缺某人」先想到這個差異。
- 排查順序：`firebase auth:export` 找真實 uid → Firestore REST 查 `user_bindings/{uid}` → 缺綁定就用 REST PATCH 補一筆（email/name/uid/createdAt 四欄位）→ MCP 驗證人數 +1。完整指令與過濾規則細節見 `references/share-directory.md`。
- 合成 uid（`user-數字`，本機管理員建立）不存在於 Firebase Auth，分享給它對方永遠無法登入查看 — 不要為了「開放這類帳號」改前端過濾邏輯；正解是補真實 uid 的 user_bindings。

## 安全規則
1. `create_task`：Gary 偏好直接建立、事後摘要回報，不需逐字先確認；只有標題或內容不明確時才先問。
2. `permanently_delete_task`、`empty_trash`：不可逆，必須使用者明確指示才可用。
3. 誤刪／誤改優先用 `undo_action` 還原（只還原自己帳號的操作，資料已被後續修改時會拒絕）。
4. 大量批次操作前先 `query_tasks` 列出將受影響的任務讓使用者過目。

## Gaa 任務與照片附件
- 使用者說「加到 Gaa 任務」時，目標是 personal-tasks 任務系統，不是 Google Calendar；除非使用者另外要求，不要把同一內容寫入行事曆。
- 使用者要求「附上照片」時，流程是：`create_task` → `create_file_upload(kind="image")` → 以回傳的短效 URL HTTP PUT 上傳 → `finalize_file_upload` → `list_task_files` 回讀驗證。
- 「加到 Gaa」＋指定時限（例：「今天晚上七點回覆」）：`create_task` 直接帶 `schedule_sets`（用 `parse_schedule_text` 先解析）＋ `status: "scheduled"`，一併設到點推播 alert；完成後用 `query_agenda` 回讀該日驗證 occurrence（時間、`allDay:false`、state）。任務備註要含完整來源資訊（留言者、聯絡方式、原文明細），讓 19:00 提醒跳出時不必再回頭找截圖。
- 「幾點提醒我」類需求除任務本身的 inApp/push alert 外，可再加一道 Hermes `cronjob`（one-shot ISO 時間）在對話裡推播，附上待辦內容與草稿——雙保險，任務網站提醒沒開也不會漏。
- `kind="image"` 的檔案大小上限為 102400 bytes；超過時保留原始比例、只做 JPEG 壓縮或縮放，不裁掉關鍵內容，並在回覆中說明附件已壓縮。
- 任務標題、附件名稱與照片內容若已由使用者明確指定，直接建立；不要因為附件流程再重問一次。建立後回報任務標題、附件名稱及驗證結果。
- 相關 MCP JSON-RPC 與上傳欄位範例見 `references/image-attachment-upload.md`。

## 慣例
- 日期時間一律用網站的智慧日期引擎（`parse_schedule_text`）解析日期、時間、範圍、重複與提醒文字，只回傳候選、不直接儲存。
- 要建立「今天」的全天任務時，傳入 `今日`（或明確的 `YYYY-MM-DD`）即可；`今日全天` 可能無法產生候選，勿直接假設解析成功。建立後必須用 `query_agenda` 回讀確認 `allDay: true`、日期正確與狀態為待辦／排程中。
- 查詢結果大時只摘要在地回覆，不要整包貼 JSON。
- 繁體中文回覆。