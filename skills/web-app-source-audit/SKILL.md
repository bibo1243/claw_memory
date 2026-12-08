---
name: web-app-source-audit
description: "盤點／審查線上部署 web app 的完整功能：快照線上原始碼、沿 import 圖下載全模組、以 UI 字串定位功能、平行子代理深度掃描，產出功能×痛點對照清單。適用 TKCY 個人生態系（personal-tasks、personal-habits、getnote-browser 等）及任何已部署 SPA/PWA。"
version: 1.0.0
---

# 線上 Web App 原始碼功能盤點

觸發時機：
- 使用者要求「列出這個 app 的所有功能」「把功能一一拆解」「這個網站做了什麼」
- 比對線上版與本地快照差異、審查部署內容
- 任何需要以原始碼為證據回答「線上現在有哪些功能」的任務

## 核心原則
**以線上版為權威**。本地快照（部署目錄、舊 repo）可能落後數週甚至已刪除。Gary 的 TKCY 個人生態系更新頻繁——2026-09 盤點 personal-tasks 時，本地 `repair-website/public/personal-tasks` 已不存在、`q-villa-deploy` 快照落後整整一個大版本（app.js 1.6MB vs 線上 3.1MB）。先驗證，再動手。

## 步驟

1. **確認線上可達與實際路徑**
   ```bash
   curl -sL -o /dev/null -w "%{http_code}" "https://<site>.web.app/<subpath>/"
   ```
   根路徑可能回 redirect stub（personal-tasks 的 /personal-tasks/index.html 只有 30 bytes），真正 app 頁在目錄根。抓頁面找 `<script src>` 與 `?v=` 版本參數——同一版本參數套用在所有資源上，抓全部檔案時都帶著，確保快照一致。

2. **比對線上 vs 本地（若本地有快照）**
   ```bash
   md5 -q <local>/app.js; curl -s "<url>/app.js?v=<ver>" | md5
   ```
   hash 不同＝本地過時，全部以線上為準。檔案大小差一倍是快速警訊。

3. **下載完整模組圖**（放 /tmp/<app>-live/）
   - 先抓入口：index.html 引用的 js/css/manifest
   - 靜態 import：`grep -oE 'from "\./[^"]*"' app.js | grep -oE '\./[^"]*' | sort -u`，逐一 curl
   - 動態 import（懶載入模組）藏在 `` import(`./ai/xxx.mjs?v=${...}`) `` 裡，要另外 `grep 'import('` 找
   - 子目錄模組（`./ai/`、`./modules/`）也要跟到底
   - 404 會回 Firebase 錯誤頁（約 21KB）——`wc -c` 和 http code 並列判讀，別把錯誤頁當模組

4. **定位功能：grep UI 字串優先於讀程式碼**
   繁中 app 直接 grep 引號內中文字串：
   ```bash
   grep -oE '"[^"]*(收件匣|行事曆|提醒|延後)[^"]{0,30}"' app.js | sort -u | head -40
   ```
   結構性錨點同樣有效：`data-view="..."`、`data-action="..."`、`state.modal === "..."`、manifest 的 `shortcuts`、`aria-label`、CSS class 前綴（`grep -oE 'aiw-[a-z-]+' styles.css | sort -u`）。

5. **大檔案（>3 萬行）用平行子代理分工**
   依功能域切 3 份左右（如：核心 CRUD／排程行事曆／介面與系統層），每份 context 要自足：檔案絕對路徑、建議 grep 的中英關鍵字、輸出格式（功能名＋1-2 句說明＋對應痛點，直接列完整清單不要省略）。
   - **每個子代理 scope 要窄**：單一功能域＋明確指定模組檔名。橫跨多個大檔案的寬 scope 會在 600s 逾時（實測：兩份窄 scope 成功、一份最寬的逾時）。
   - 逾時就自己接手：grep 定位行號 → read_file 分段讀，不要重派同樣寬的 scope。

6. **產出格式**：分域章節的「功能 × 痛點」對照表（表格或條列），結尾給一條「設計哲學／防線總結」。Gary 對「N 項功能＋四條防線」式的收尾反應良好。開頭或結尾附驗證依據（版本號、總行數、快照時間），強調「全部經原始碼驗證，非推測」。

## 陷阱
- 別用 `head`/`tail` 判讀抓下來的檔案是否正確——404 錯誤頁開頭是合法 HTML，要配 http code。
- manifest.webmanifest 的 `shortcuts`、`start_url`、`description` 是官方功能摘要，免費情報。
- 測試檔名（`*.browser.test.mjs`、`*.contract.test.mjs`）本身就是功能清單：`agenda-drag-reliability`、`task-snapshot-recovery` 直接告訴你功能意圖。
- 子代理回報是自述——功能存在與否以你自己的 grep 佐證為準（本次所有關鍵功能都另用 grep 驗證過）。

## References
- `references/personal-tasks-module-map.md` — personal-tasks 線上版模組地圖與版本辨識（worked example，含 AI 工作台 20+ 子模組清單）
