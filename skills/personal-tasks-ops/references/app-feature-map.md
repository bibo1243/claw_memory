# personal-tasks 前端功能地圖（2026-09-06 線上版 v20260906_google_calendar_boot_guard1）

全程式碼驗證的功能盤點＋原始碼導航。用於：回答「這個 app 有什麼功能」、定位功能實作位置、評估修改影響範圍。行號會隨版本漂移，以搜尋錨點字串為準。

## 0. 權威來源與陷阱

- **本地快照會過時**：`repair-website/public/personal-tasks` 已不存在；`repair-website/q-villa-deploy/personal-tasks` 是舊版（app.js 1.6MB）。線上版 app.js 已 3.1MB／70,797 行。**先比對 md5（`curl -s <url>/app.js | md5` vs 本地），不一致就抓線上版**。
- `/personal-tasks/index.html` 是 30-byte 轉向頁；真正的 HTML 在 `/personal-tasks/`（root），內含帶 `?v=<版本>` 的資產清單。抓檔時保留 `?v=` 參數最保險。
- 已下載的完整快照在 `/tmp/pt-live/`（app.js、styles.css、各模組、modules/）。session 重生後需重抓。
- **分析 app.js 的手法**：7 萬行不可整讀。先 `grep -n "<中文字串或函數名>" app.js` 拿行號 → `sed -n 'A,Bp'` 讀區段。UI 字串幾乎都是繁中，grep 中文最有效。
- **子代理掃描陷阱**：單一子代理掃整個 app.js 會撞 600 秒 timeout。要拆（核心任務／排程行事曆／介面系統三路平行），並在 context 給預先抓好的小檔案路徑與具體 grep 錨點。

## 1. 資訊架構（側欄）

- `QUICK_VIEWS = ["inbox","someday","library","today","recent","shared","done","trash"]`（app.js ~L503）。日誌(journal)與行事曆是獨立 nav。AI 工作台、所有筆記(Get筆記)是側欄開關。
- 彈窗種類（`renderModal()` ~L25550）：calendar-month-day-overview / task-organizer / google-calendar-event / daily-mood / daily-mood-ai-review / create / schedule / task-editor / calendar-removal / schedule-scope / recurring-completion / agenda-batch-placement / agenda-picker / calendar / share / rename-file / image-preview / notifications / shortcuts / history / redo / app-password / personal-ai-settings / api-keys / calendar-data-reset / account-data-delete。
- 設定抽屜 `renderSharedSettingsContent()`（~L15371）：顯示與閱讀（字級五段/主題五種/電子墨水/已完成區/所有筆記開關）、通知與帳號（通知/本次操作undo/App密碼/AI與模型/任務API·MCP/AI工作台管理/隱私政策）、資料與帳號（清除全部行事曆/刪除帳號兩階段/登出）＋管理者切換使用者(impersonation)。

## 2. 模組 → 功能對照

| 檔案 | 功能 |
|---|---|
| schedule-engine.js | 智慧日期引擎：parseScheduleInput（明天/下週一/3天後/7/15/每天/每3天/每週一二三 09:00-12:00/下週工作日/**完成後N天**/「提前N分鐘」提醒後綴）；RRULE 編譯/展開/描述（含「第2個星期一」「最後一個星期五」）；recurrence 生命週期 active/paused/stopped；多排程組 schedule sets；planScheduleMutation（僅本次/此次及以後/整個系列） |
| calendar-workspace.js | 年/月/週/日/agenda 五視圖；週欄寬 7 段、時間軸 11+ 段 zoom＋pinch；月列高 preset；backlog 側欄常數 |
| agenda-model.js | 議程：15 分鐘 snap、縮放層級、重疊 lanes、open-ended 時間、**完成後重複**下一輪計算（calculateNextAfterCompletionSelection） |
| offline-sync.js (4,032行) | IndexedDB 佇列、欄位級三方合併、六狀態儀表板、離線圖片（≤150KB/30張）、救援任務、跨分頁 Web Locks |
| task-tree.js | 無限子任務樹、孤兒升根、循環防護、祖先/後代查詢 |
| task-collaboration.js | 三角色成員（owner/editor/viewer）、能力矩陣、editor 提案改期→owner 核准 |
| task-status-catalog.js / task-status-icons.js | 9 內建狀態＋自訂狀態/圖示 |
| task-library.js / task-view-order.js / task-virtualization.js | 任務庫、每視圖獨立手動排序、>160 列虛擬滾動 |
| global-search.js | ⌘K 多詞 AND、評分排序、分組（未完成/已完成/日記/垃圾筒）、進階篩選 |
| getnote-task-merge.js / getnote-time.js | Get筆記→任務匯入；LOCAL_OWNED_FIELDS 保護本地修改不被重新匯入覆蓋；Asia/Taipei 時區處理 |
| google-calendar-range-cache.mjs / google-calendar-error-recovery.mjs | GCal 範圍快取、連線/儲存/刪除錯誤復原（OAuth 手動重連、事件雙向編輯不寄賓客通知） |
| ai/*.mjs | ai-access（白名單＋個人Key雙軌）、firestore-change-plan（AI 變更白名單 6 操作、禁永久刪除、上限100）、applied-project-membership（套用後歸專案）、workbench-error-recovery（13 種錯誤訊息）、personal-provider |
| task-snapshot-recovery.js / task-snapshot-expectation-ledger.js | 雲端回空時唯讀快照救援＋一鍵復原；本機變更預期帳冊壓過延遲舊快照（防刪除閃回） |
| schedule-draft-rebase.mjs | 排程草案儲存前與遠端語意比對（防蓋掉他人修改） |
| modules/*error-recovery*.mjs | 七領域（offline/task-file/task-domain/scheduling/task-operation/google-calendar/settings-account）統一錯誤分類→中文訊息→可否重試 |

## 3. 功能亮點（與痛點對應，精華版）

- **收件匣收集→任務整理台批次歸類（⌘⇧M：專案/標籤/日期/Someday 四分頁）**：解決「一想到就要分類」。
- **四道刪除保險**：軟刪除→Undo/Redo 動作歷史（before/after 快照）→垃圾筒撿回→本機最後快照救援；批次有上限保護＋整批回滾。
- **重複排程**：RRULE 全支援＋完成後重複（做完才算下一輪）＋暫停/停止可還原＋修改範圍三選。
- **行事曆拖放排程**：任務拖 15 分格、拖尾端設時長、拖頂部設整日、已有行程仍可並排、重疊 lanes、月曆點日總覽、小萬年曆拖日期、待排區(backlog)常駐。
- **AI 草案核准制**：先草擬→可編輯→關係圖→核准才套用；變更白名單禁永久刪除。
- **日記 AI 點評**四模式：溫柔的鏡子/問題六層模型（環境→行為→能力→信念→身分→願景）/潤稿/自訂提示詞；只存點評不改原文。
- **手機**：左右滑調階層、滑動換頁、專屬首頁帶數字徽記、FAB 可拖曳。
- **主題**：標準/彩虹/暗黑/賽博龐克/像素＋電子墨水模式（停動畫灰階）。
- **設計哲學四防線**：先收集後決策／做錯回得去／量大不失控（樹狀＋虛擬化）／AI 自動化但核准制。

## 4. 痛點對照總表

完整功能×痛點表格（約 150 項，含每項「它是什麼＋解決什麼痛點」）已在本 session 對話中交付給使用者；若需重建，以此檔 §2-§3 為骨架，痛點欄格式為「→ <痛點>」。典型痛點映射：收件匣=放置成本、狀態引擎=等待追蹤、重複=手動重建必漏、拖放=表單太慢、四道保險=誤刪恐懼、虛擬化=大量卡頓、離線=斷網、AI 核准制=怕亂改。
