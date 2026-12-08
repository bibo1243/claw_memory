# Scheduled report source reconciliation

適用於「上次成功報導後～本次執行」的跨來源增量報導。

## 可重複流程

1. 先取得 `Asia/Taipei` 的精確執行時間；只讀兩個 cron output 目錄中按檔名排序的最近少量檔案，選出最近一份含有實際 `Response` 的成功報告。
2. 以該報告的 `Run Time` 作為 cutoff；若沒有成功報告，才使用最近 24 小時，並在報告中明示首次基準。
3. 先讀取上一份 Response，建立已報告項目的去重鍵：
   - Email：thread/message ID 優先，其次為寄件者＋主旨＋實際日期。
   - Calendar：event ID；沒有 ID 時用標題＋開始時間。
   - Notes/錄音：note ID、來源 URL 或名稱＋修改時間。
   - Tasks：task ID，並比較可見欄位與 next occurrence。
4. Email 搜尋可用日期篩選做候選集，但必須以 `internalDate` 或 RFC 822 header date 轉成台北時間後再與精確 cutoff 比較；候選 thread 再用 `gog gmail get --format=full` 取全文，避免把搜尋摘要當正文。
5. Calendar 必須先取得指定 calendar ID，再分別查「冠葦行程」與「慈光暨附設機構」。只回報新增、修改、衝突或首次進入兩天準備窗口的事件；同一活動出現在兩個日曆時保留原始 event ID，標示「疑似重複」，不要自行合併。
6. Apple Notes 的修改時間可用 AppleScript 逐筆查詢。不要依賴英文 `date "..."` 字串，因 macOS locale 可能無法解析；穩健做法是以 `((current date) - 秒數)` 做粗篩，或由 shell 產生 epoch／元件後再比較。查到候選後再用 memo 讀取筆記正文，僅摘要增量內的新版本。
7. 任務來源若 `/personal-tasks/` shell 可載入但 MCP initialize 回 404，分類為「未驗證的後端可用性」，不可寫成「沒有任務」；可做一次有限的瀏覽器 fallback，若無可用已登入頁面則保留此限制。
8. Tavily 無法使用時，以 Google News RSS 作唯讀 fallback；保留標題、來源、pubDate、連結，只根據 feed 能支持的內容摘要，並標明未開啟全文。新聞排序先轉換為台北時間。

## 交付前閘門

- 每一節都要有本次工具證據；未完成查詢必須明示限制。
- 沒有新增資料的節次仍需保留，寫「本次沒有新增資料」，不要回貼上一份全文。
- 兩天前提醒也要以 event ID 與上一份 Response 去重；只有新進入窗口或內容異動才提醒。
- 最終只輸出一份繁體中文報導，不夾帶工具輸出、內部錯誤或執行狀態。
