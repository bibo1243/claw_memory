# getnote-browser（Get筆記瀏覽器）— API 與實作筆記

App 位置：`ams-source/public/getnote-browser/`（2026-08-26 建立）。Gary 的真實金鑰已存在他的瀏覽器 localStorage。

## 得到大腦（Get筆記）OpenAPI

權威參考：官方 CLI 原始碼 https://github.com/iswalle/getnote-cli（`internal/client/client.go` 有全部端點與欄位結構，比官網文件完整）。

- Base：`https://openapi.biji.com`；認證要**兩個 header**：`Authorization: Bearer <APIKey>` ＋ `X-Client-ID: <cli_開頭ID>`。
- CORS 全開（`Access-Control-Allow-Origin: *`）→ 純前端直連即可，不需後端代理。
- 金鑰取得：知識庫網頁版（biji.com/subject）頂部「API 設置」，或 CLI `getnote auth login`（憑證落在 `~/.getnote/config.json`，`gk_live_…` 開頭）。OpenAPI 需會員。
- `GET /open/api/v1/resource/note/list?limit=&cursor=` — 由新到舊，回 `has_more/cursor/total`。note 欄位：`note_id/title/content/note_type/created_at('YYYY-MM-DD HH:mm:ss')/tags:[{id,name}]/audio.original/web_page.content`。
  - `content`=AI 摘要 markdown；`audio.original`=逐字稿原文；`web_page.content`=網頁全文。`note_type` 實測有 plain_text/link/img_text/recorder_audio/**meeting**/classroom_audio。
- `GET /open/api/v1/resource/note/detail?id=` — 完整單筆（list 可能省略 audio/web_page；開詳細視窗時補抓並合併回列表物件）。
- `POST /open/api/v1/resource/recall {"query","top_k"}` — 全域語意搜尋，回 `data.results[{note_id,title,score,…}]`（只有片段，要再抓 detail 才有全文）。知識庫內搜尋是 `/resource/recall/knowledge`（多一個 topic_id）。
- `GET /open/api/v1/resource/rate-limit/quota` — `data.read.daily{used,limit,remaining,reset_at}`（Gary 帳號：每日讀取 20,000）。
- 限流：**每秒 2 請求（QPS）**，超過回 HTTP 429「請求頻率超限」；每日額度另計。掃整個月（12+ 頁）很容易撞到。

## App 已內建的模式

- 一鍵設定網址：`#k=<key>&c=<clientId>` 存入 localStorage 後立刻 `history.replaceState` 從網址抹除。
- 多把金鑰輪替：`state.keys[]`；收到 429 → `rotateToNextKey()`（標記 `rateLimitedUntil=now+65s`、切下一把可用金鑰重打同一請求）；全部都在冷卻才顯示倒數條（startCooldown）＋「立即重試」按鈕。
- 萬年曆筆數泡泡：每月只掃一次（`monthsScanned` Set）；mode='month' 掃到目標月 1 日就停、每抓一頁即 `renderCalendar()` 漸進填泡泡；`dayCounts['YYYY-MM-DD']` 快取。
- 橡皮筋範圍選擇：calGrid 上 pointerdown/move/up ＋ `setPointerCapture`；有移動才算範圍（`loadRange(a,b)` 顯示起訖日間所有筆記），原地放開＝單日選取並清範圍。CSS `touch-action:none` 防手機拖曳時捲動。
- 繁體搜尋：opencc-js CDN（`full.min.js`），`t2s(查詢)` 後再打 recall（官方資料以簡體為主）；CDN 失效時退回原字串查詢，不會壞。

## 該次踩的坑（下次直接避開）

1. **卡 spinner**：在 `try` 內、`finally` 重設 loading 之前呼叫 renderList() → 永遠渲染載入中。正確模式：catch 只記 `failedMsg`，finally 重設旗標，之後統一渲染一次。
2. **閉包吃舊資料**：detail 補抓後要把原文合併回列表項，必須 `Object.assign(state.notes[idx], data.note)`（原地改）；用 `{ ...old, ...new }` 換新物件會讓卡片按下載鈕的閉包還指向舊資料（症狀：下載的 MD 缺逐字稿）。
3. **Playwright 測 pointer 互動**：合成 `.click()` 不會觸發 pointerdown/pointerup 監聽器（橡皮筋會完全沒反應）。要用 `page.evaluate` 內 `dispatchEvent(new PointerEvent(type,{clientX,clientY,bubbles:true}))` 帶真實座標；找格子比對 `dataset.key`，不要比對文字節點（裡面還有泡泡數字）。
4. **http.server 殭屍程序**：port 被 IPv6 listen 但 curl 回 000/Empty reply —— `lsof -ti :PORT | xargs kill -9` 再重開。背景程序顯示 exited 不代表 port 真空了。
5. **月份掃描耗時**：Gary 的帳號單月可到 150+ 筆（12+ 頁、QPS 限制下數秒～十幾秒）。測試要用 `waitForFunction` 輪詢完成訊號，不能固定 sleep 幾秒就檢查。
