# personal-tasks 線上版模組地圖（2026-09-06 快照 worked example）

版本：`20260906_google_calendar_boot_guard1`（APP_VERSION 常數、manifest start_url、SW 殼層版本三處一致）
線上 URL：`https://tkcy-personal-tasks.web.app/personal-tasks/`（root 是 30-byte redirect stub，真 app 在目錄根）
規模：app.js 70,797 行 / 3.1MB；styles.css 29,540 行；offline-sync.js 4,032 行
本地對照：`repair-website/public/personal-tasks` 已不存在；`repair-website/q-villa-deploy/personal-tasks` 是舊快照（app.js 1.6MB，落後一個大版本）。

## 抓檔要點
- 所有資源帶 `?v=<APP_VERSION>`。
- 靜態 import 用 `grep -oE 'from "\./[^"]*"' app.js`；動態 import 另外抓 `import(`（AI 工作台是懶載入：`./ai/workbench.mjs` + `./ai-workbench.css`）。
- 404 回 ~21KB Firebase 錯誤頁（HTML），用 http code 判斷，勿只看檔案大小。

## 頂層結構錨點
- `QUICK_VIEWS = ["inbox","someday","library","today","recent","shared","done","trash"]`
- `state.modal ===` 共 18+ 種彈窗（task-organizer / daily-mood / daily-mood-ai-review / google-calendar-event / schedule-scope / recurring-completion / agenda-batch-placement / share / notifications / shortcuts / history / app-password / personal-ai-settings / api-keys / calendar-data-reset / account-data-delete …）
- 設定抽屜 `renderSharedSettingsContent` 三段：顯示與閱讀（字級五段/主題/eink/所有筆記開關/已完成區開關）→ 通知與帳號（通知/本次操作/App 密碼/AI 與模型/任務 API・MCP/AI 工作台管理/隱私政策）→ 資料與帳號（清除全部行事曆/刪除帳號/登出）
- admin impersonation 限 `bibo1243@gmail.com`

## AI 工作台（ai/ 子目錄，20+ 模組）
入口三處（側欄/手機首頁/任務卡 ai-entry.css spark 鈕）。管理中心五分頁：對話/連線/指令庫/記錄/巡檢。

| 模組 | 職責 |
|---|---|
| workbench.mjs | 主 controller（159KB），render + 事件 |
| ai-planner.mjs | prompt 建構、回應解析、job kind |
| broker-client.mjs / permanent-connection.mjs | Mac Ollama broker 連線、一次性安裝配對（HTTPS 強制、2 分鐘低頻心跳、無工作不載模型） |
| deep-planner.mjs | 深度規劃三段管線（outline→blueprint→detail，每批 3 母/4 子，checkpoint 續跑、單段 repair） |
| change-set.mjs / demo-ai.mjs | 草案白名單驗證（6 種操作、禁 permanent_delete、trash 需 confirmed）/ 測試模式模擬器 |
| context.mjs / interaction-intent.mjs | AI 讀取範圍最小化（9 欄位摘要＋排程統計）/ 規劃 vs 閒聊意圖分類（動詞＋名詞正則） |
| audit-engine.mjs | 每週巡檢五類風險計分：missed_schedule(88↑)/overdue(82↑)/stalled(46↑)/waiting_too_long(58↑)/aged_inbox(34↑)/project_without_next_action(67)，報告自動對帳結案 |
| draft-*.mjs（accumulator/expansion/ids/layout/relationship） | 草案累積合併、展開、id 物化、版面、關係圖 |
| schedule-conflicts.mjs | AI 排程與現有行程重疊預檢 |
| model-catalog.mjs | Ollama 模型目錄（active window 20 分鐘） |
| *-error-recovery.mjs | 七大領域錯誤分類→中文訊息→可否重試→資料現況保證 |

快速動作：`QUICK_ACTIONS = full_plan / suggest_tags / thinking_angles / gtd_review / title_from_notes`；輸出位置 `append_notes / replace_notes / replace_title / suggest_tags / change_set`。核准以單一 Firestore transaction 寫入；AI 變更不入 undo/redo 歷史。

## 離線同步（offline-sync.js）
- `mergeOfflinePatch`：base/remote/local 三方欄位合併；tags 有專門 add/remove 合併（`mergeTagOperations`）
- 未變更的系統欄位自動讓給雲端（NON_CONFLICTING_SYSTEM_FIELDS）
- 權限衝突→救援任務（recovery journal、圖片遷移、可下載 JSON 備份）
- IndexedDB `personal-tasks-offline-v1`；跨分頁 Web Locks

## 其他高價值錨點
- 智慧日期：`parseScheduleInput`（schedule-engine.js）——「明天/下週一/每3天/每週一二三 09:00-12:00/下週工作日/完成後N天/…提前N分鐘」，候選制不直接寫入
- 重複：RRULE 完整（BYDAY 含「第N個星期X」「最後一個星期X」），lifecycle active/paused/stopped，修改範圍僅本次/此次及以後/整個系列
- 五層刪除保險：softDelete → undo/redo(actionHistory) → 垃圾筒 → last-known snapshot（唯讀保護）→ expectation ledger（防刪除閃回）
- Get筆記：`getnote-task-merge.js` 的 LOCAL_OWNED_FIELDS 保護本地修改不被重新匯入覆蓋
