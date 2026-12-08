---
name: vps-selfhosting
description: 把個人 app 部署到 VPS（騰訊輕量等）自架：Nginx 靜態站＋自建帳密後端取代 Firebase、Firestore 資料移植、SSH/防火牆加固。涵蓋部署流程、後端遷移模式與已驗證陷阱。
---

# VPS 自架部署（個人 app 脫離 Firebase）

## 觸發時機

- Gary 要求把 `ams-source/public/*` 的個人 app 部署到自己的 VPS（而非 Firebase Hosting）。
- App 原本依賴 Firebase（Auth/Firestore/Storage）但需要大陸可用 → 自建後端是唯一徹底解（GFW 擋 googleapis/gstatic，前端怎麼改登入方式都沒用）。
- 在 VPS 上新增站點、加後端 API、加照片上傳。

## 標準部署流程（全新 Ubuntu VPS）

1. **連線**：`sshpass -p '<密碼>' ssh ubuntu@IP`。密碼含特殊字元時整串用單引號包住（騰訊自動密碼常含 `[]()$`）。
2. **基礎**：`apt-get update && apt-get install -y nginx`（Ubuntu 26.04 內建 node 22/npm）。
3. **打包上傳**：本機 `tar -czf`（`--exclude` 掉 `*.test.mjs`、fixture、prototype），`scp` 上去解壓到 `/var/www/<app>`，`chown www-data`。
4. **Nginx**：用本地 `write_file` 寫好 conf 再 `scp`＋`cp`——**不要用 heredoc over SSH**（會被遠端 shell 截斷，nginx -t 報 unexpected end of file）。
5. **防火牆**：`ufw allow 22/tcp && ufw allow 80/tcp && ufw --force enable`；加裝 `fail2ban` 防 SSH 爆破。
6. **SSH 金鑰加固**：本機公鑰 append 進 `~/.ssh/authorized_keys`（驗證 `ssh -o BatchMode=yes` 可登入）後，改 `PasswordAuthentication no`（同時改 `/etc/ssh/sshd_config` 與 `sshd_config.d/50-cloud-init.conf`）＋`systemctl reload ssh`。
7. **驗證**：從本機 `curl -w "%{http_code} %{time_total}s"` 測首頁/大檔；`ping` 看延遲（台灣→廣州約 160ms）。

## 自建後端取代 Firebase

已驗證的完整模式（Express + better-sqlite3 + systemd）見 `references/firebase-to-sqlite-migration.md`。要點：

- 對齊原 Firestore 語意：main + `journal-*` 文件、樂觀鎖（`expectUpdatedAt` 版本戳，衝突回 409）、dashboard merge 寫入。
- 前端用 adapter 檔（`cloud-adapter.js`）隔離，app.js 只改 12 個觸點；`onSnapshot` 改 20 秒輪詢。
- 現成程式碼在 `ams-source/personal-habits-server/`（server.mjs、migrate-import.mjs、personal-habits.service 範本），新 app 可複製改造。

## 已驗證陷阱

- **UI 操作決策點先給手動選單**：Gary 在購買頁等 UI 操作若 agent 端自動化（computer_use 未裝、AppleScript 卡權限）拖慢節奏，他會直接說「你直接告訴我要怎麼選好了」——此時立刻改給逐步手動點選清單（含具體推薦選項＋理由），不要再嘗試裝自動化工具。伺服器端無 UI 的操作他樂意整包交辦（貼 SSH 帳密說「幫我部署」）。
- **macOS tar 的 `LIBARCHIVE.xattr` 警告**：無害，解壓正常，不用處理。
- **systemd 報 unit "masked"**：`systemctl unmask <name>` 後再 enable。
- **遠端寫 conf 檔**：heredoc 會截斷（尤其內含 `$host` 等變數）；一律本地寫好再 scp。
- **`node --check <file>`**：改完前端 JS 一定跑一次，抓 `await` 誤置於非 async 函數等語法錯。
- **照片上傳**：multer memoryStorage → 寫 `/opt/<app>/data/photos/<uid>/<date>/`，Nginx `location /photos/` alias 映射（唯讀）；刪除 API 必須驗 URL 前綴屬於本人 uid 防目錄穿越。
- **Nginx + `/api` 代理**：`client_max_body_size 10m`（照片）、`proxy_pass http://127.0.0.1:<port>`。
- **`/photos/`（或任何含 jpg/png 的 alias 目錄）回 404**：regex `location ~* \.(jpg|png|...)$` 優先於一般 prefix location，把照片請求攔去 root 找不到。解法：改成 `location ^~ /photos/ {...}`（`^~` 跳過 regex 檢查）。症狀：`nginx -t` 過、目錄 403/檔案 404、error log 顯示去 root 找。
- **遠端多行編輯/含引號的 sed**：over-SSH 單行命令裡再包 `'sed -i "s|...|...|"'` 會引號衝突炸掉。一律本地 `write_file` 寫小腳本 → `scp` → `ssh 'bash /tmp/fix.sh'`。與 conf 檔同一原則：本地寫好、遠端只執行。

## 自建 auth 後端的功能擴充流程（忘記密碼、永久登入等）

Gary 對自建後端的 app 提功能（2026-10-02 實作過：忘記密碼寄信＋token 滾動續期＋動畫教學＋三語 i18n）：

1. **先盤點後端現況再設計**：`systemctl status <名稱>` 服務名可能不是目錄名（`personal-habits-server/` 目錄對應的 unit 叫 `personal-habits`）——`inactive` 不代表服務掛了，先 `ss -tlnp` 對 port 再下結論。
2. **寄信**：廣州輕量機房**直連 `smtp.gmail.com:465` 是通的**（`/dev/tcp` 探測驗證），Gmail API 443 反而不通。用 Gary 的 Gmail＋應用程式密碼＋nodemailer；API 型郵件服務（Brevo 443）也通，當備援。本機 gog 的 OAuth token 在 Mac 鑰匙圈，搬不上 VPS。
3. **勿假設「每天重登」是 bug 就改登入邏輯**：先確認 token TTL 與前端 session 儲存（localStorage）——真正的根因常是純 HTTP（瀏覽器清儲存＋「不安全」警告同源）。滾動續期（回應帶 `X-Renewed-Token`、滿 12 小時換新）即可讓活躍用戶永不過期。
4. **忘記密碼安全模式**：token 只存 SHA-256 雜湊、30 分鐘單次有效、Email 不存在也回 ok（防帳號探測）、重設成功後更新 `pw_changed_at` 使舊 token 全失效＋清該帳號其他待用 token、限速（同 Email 60 秒一次）。
5. **UI 功能（教學/引導）先過 grill-me** 再實作；重設連結用 `#reset=TOKEN` hash 深連結（SPA 慣例）。
6. **部署前回復點**：從線上 curl 每個要改的檔案到 `/tmp/<app>-restore-<日期>/`＋本地 server.mjs 一併快照。ams-source 是 git repo，但 **OneDrive 上 git status 會逾時**——不要等它，直接用 /tmp 快照。

### 改完後端前端一起驗證（本機）

- `node --check` 每個改過的 .js/.mjs。
- 跑 `public/personal-habits/*.test.mjs` 相關測試；**新舊版都跑**（把快照複製到 /tmp 對照）——cloud-sync.test.mjs 有 13 個既有環境失敗、與本次改動無關，別誤判成自己弄壞。

### 回溯前先抓線上現場

任何改動（部署、回溯、修資料）前，先把要動的線上檔案 curl 到 `/tmp/<app>-restore-<日期>/`＋本地關鍵檔一併快照。資料庫層級的還原點是每小時備份（見「備份與回溯」），改 db 前可先手動跑一次備份腳本當還原點。

## 備份與回溯

部署完成的 app 立刻建三層備份（Gary 2026-10-03 明確要求「每小時備份＋可回溯」）：

- **VPS 每小時**：cron 整點跑 `templates/hourly-backup.sh`（SQLite .backup＋photos tar，保留 48 份）。裝完**手動跑一次驗證**再算完成。
- **Mac 每日離機**：Hermes cron 每日跑 `templates/mac-pull-backup.sh` 拉回 OneDrive（保留 14 天）。VPS 炸了也有一份。
- **整機快照**：騰訊 API 手動建（`CreateInstanceSnapshot`，金鑰存本機 .hermes .env）；輕量 API **沒有**自動快照排程（AutoSnapshotPlan 動作不存在），別浪費時間試。
- 回溯 SOP 與騰訊 API 簽名呼叫法：`references/backup-restore-system.md`。

## 現役部署

- personal-habits → 騰訊輕量廣州 `ubuntu@106.55.18.124`（詳見 memory）。Firebase 版 tkcy.web.app 已成孤本，**不可兩邊同時寫**。詳見 `references/personal-habits-auth-tutorial-20261002.md`。

## 相關技能

- `personal-page-app-builder`：app 本體的建置/改版（本技能只管 VPS 上線與後端）。
- `deploy-personal-tasks-firebase`：personal-tasks 仍在 Firebase Hosting 的部署流程。
