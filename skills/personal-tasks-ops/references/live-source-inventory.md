# 個人任務網站線上原始碼盤點法

功能盤點、行為核對、部署後差異確認都用這套。核心原則：**live 為權威，本地快照只是參考**。

## 基底網址與行為
- 站台：`https://tkcy-personal-tasks.web.app/personal-tasks/`（專屬 Firebase Hosting site tkcy-personal-tasks）
- 不帶尾斜線的 `/personal-tasks` 回 30-byte 純文字 `Redirecting to /personal-tasks`（HTTP 200）；curl 抓 index.html 必須用尾斜線網址，或加 `-L`。
- index.html 的資源都帶版本參數 `?v=<APP_VERSION>`（例 `20260906_google_calendar_boot_guard1`）；shell 快取版本另以 `?_sw=` 傳給 service worker。抓 app.js 記得帶 `?v=…`。

## 抓取步驟
1. `curl https://tkcy-personal-tasks.web.app/personal-tasks/ -o index.html`。
2. 從 index.html 列出外層資源（`appearance-theme.js`、`display-mode.js`、`sw-migrate-*.js`、`styles.css`、`ai-entry.css`、`manifest.webmanifest`、`app.js`）逐一 curl。
3. 模組清單不用猜：`grep -oE 'from "\./[^"]*"' app.js | sort -u` 直接列出所有相對 import（含 `ai/` 子目錄的 `.mjs`），逐一 curl。已知模組家族：agenda-model、calendar-workspace、schedule-engine、schedule-view、offline-sync、global-search、task-tree、task-collaboration、task-deletion、task-library、task-status-catalog/icons、task-view-order、task-virtualization、keyboard-navigation、workspace-layout、calendar-source-preferences、getnote-task-merge/time、google-calendar-*、settings/task-*/scheduling/offline-*/workbench 各 error-recovery、ai/ai-access、ai/personal-provider、ai/firestore-change-plan、ai/applied-change-reconciliation。
4. `manifest.webmanifest` 看 PWA 名稱、start_url、shortcuts（如「今天」捷徑）。
5. 快速驗證本地與線上是否同版：兩邊 `md5 -q app.js` 比對。

## 結構定位錨點（app.js 約 7 萬行）
- 檔頭常數：`APP_VERSION`、`APP_RELEASE_NOTES`（最新版改了什麼）、`PERSONAL_TASKS_MCP_URL`、`GOOGLE_CALENDAR_*`、`IMPERSONATION_ADMIN_EMAIL`。
- `renderModal()` 的 dispatch 表：一次列完全部 modal（create、schedule、task-editor、share、notifications、shortcuts、history、redo、app-password、personal-ai-settings、api-keys、calendar-data-reset、account-data-delete、task-organizer、calendar-month-day-overview、google-calendar-event、daily-mood、daily-mood-ai-review…）。
- `QUICK_VIEWS` 常數＋`renderSidebar()` 內的 `viewButtons`：收件匣、未來／Someday、任務庫、今天、最近更新、分享給我、已完成、垃圾筒；另有行事曆、日記（每日心情）、所有筆記（Get筆記開關）、AI 工作台。
- `renderSharedSettingsContent()`：設定抽屜全部分區（顯示與閱讀／通知與帳號／App 密碼／AI 與模型／任務 API／MCP／AI 工作台管理／隱私政策／資料與帳號）。
- 中文 UI 字串 grep（`'"[^"]*關鍵字[^"]*"'`）是找功能最快的路徑；`data-view=`、`data-action=` 列互動點。
- 本地快照的 `*.browser.test.mjs`／`*.contract.test.mjs` 檔名＝功能意圖清單（live 站不附測試檔），可用來補抓「有測試沒 UI 字串」的隱性功能。

## 盤點分工（大檔別單兵讀）
7 萬行用 `delegate_task` 拆 3 個子代理平行：
1. 核心任務：CRUD、收件匣、階層、狀態目錄、核對清單、專案／標籤、批次、拖放、垃圾桶／undo、歸檔、虛擬化、任務整理台（task-organizer）。
2. 排程與行事曆：schedule-engine（智慧日期、重複、occurrence）、calendar-workspace、agenda 拖放／重疊、Google Calendar 整合、Get筆記匯入、提醒／延後。
3. 介面與系統層：主題／eink／字級、global-search、AI 工作台與日記點評、auth／App 密碼／帳號刪除／管理者切換、offline-sync、PWA、附件。

## 本地快照現況（2026-09-06，會過期）
- `~/repair-website/q-villa-deploy/personal-tasks`：含完整測試檔，但 app.js 明顯落後 live。
- 專案規則（personalapp-agents.mdc）所記的 OneDrive `…(2026-6-27 下午3:16)/repair-website/public/personal-tasks` 路徑當天已不存在。多個本地副本並存且可能各自落後——**變更或下結論前先重抓線上、比 hash**。
