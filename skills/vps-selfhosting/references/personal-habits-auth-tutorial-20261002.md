# personal-habits 認證強化＋教學（2026-10-02 會話細節）

狀態：程式碼完成並本機驗證，**尚未部署**（等 Gary 提供 Gmail 應用程式密碼＋網域決策）。

## 改動檔案清單（權威來源 ams-source，已與線上 hash 一致後才動工）

| 檔案 | 改動 |
|---|---|
| `personal-habits-server/server.mjs` | +`pw_resets` 表、`users.pw_changed_at` 欄（ALTER TABLE try/catch 遷移）、`/api/forgot-password`、`/api/reset-password`、`maybeRenew()`（X-Renewed-Token，滿 12h 換新、TTL 90d）、readToken 檢查 pw_changed_at |
| `public/personal-habits/cloud-adapter.js` | `_req()` 讀 `X-Renewed-Token` 自動存新 token；+`requestPasswordReset()` / `resetPassword()` |
| `public/personal-habits/index.html` | 登入框加「忘記密碼」連結、+`authFormForgot` / `authFormReset` 表單、設定區+「使用教學」面板（`#tutorialStartBtn`、`#tutorialLang`）、cache-bust `?v=20261002_auth1` |
| `public/personal-habits/app.js` | `showForm` 擴為 4 表單、忘記/重設 submit handlers、boot()+`initResetLink()`（`#reset=TOKEN` hash 深連結）、`initTutorial()`＋`startTutorial()`（8 步聚光燈導覽、繁/簡/EN 即時切換、首次進站自動播、`personal-habits:tutorialSeen/Lang` keys） |
| `public/personal-habits/styles.css` | +`.auth-ok`、`.tutorial-*`（聚光燈 mask 用 `box-shadow 0 0 0 200vmax` 技巧）、reduced-motion 支援 |

## 忘記密碼安全設計

- token：`crypto.randomBytes(32)` base64url，DB 只存 SHA-256 雜湊；30 分鐘單次。
- Email 不存在也回 `{ok:true}`（防帳號探測）。
- 重設成功：更新 `pass_hash` + `pw_changed_at=now`（舊 token 全失效＝其他裝置強制重登）＋刪同帳號其他未用 token。
- 限速：同 Email 60s 一次；同 IP 每小時 10 次（Map/陣列記憶體版，重啟即清——夠用）。
- SMTP 未設定時降級：重設連結寫進 server 日誌（journalctl 可查、由管理員轉交），回 503。

## 寄信（已探測驗證）

- 廣州輕量 → `smtp.gmail.com:465` 通（`timeout 8 bash -c "</dev/tcp/smtp.gmail.com/465"`）；`gmail.googleapis.com` 不通；`api.brevo.com:443` 通（備援）。
- 方案：nodemailer＋`GMAIL_USER`/`GMAIL_APP_PASS` env（寫進 systemd unit 或 drop-in），等 Gary 給應用程式密碼。
- 本機 gog CLI 有授權但 token 在 Mac 鑰匙圈，無法搬到 VPS。

## 待辦（下個會話接手）

1. Gary 提供 Gmail 應用程式密碼 → 寫入 `/etc/systemd/system/personal-habits.service.d/mail.conf`（Environment=，chmod 600）。
2. 網域決策：有網域 → DNS A 記錄指 `106.55.18.124` → certbot/acme.sh 簽 Let's Encrypt → nginx 443 server block（/api proxy、/photos ^~ alias 複製）＋80 導 443；沒網域 → 維持 HTTP（警告無法根除，告知Gary 取捨）。443 已測通（refused=沒被擋）。
3. 部署：scp 新 server.mjs → `npm i nodemailer`（/opt/personal-habits-server）→ restart → curl 驗 `/api/forgot-password` 實寄一輪 → scp 前端 4 檔（index/app/adapter/styles）→ 線上驗證（cache-bust 生效、教學按鈕在、重設深連結開表單）。
4. 部署後把 systemd env 設定、驗證輸出補進本檔。

## 回復點

`/tmp/ph-restore-20261002/`：app.js、cloud-adapter.js、index.html、styles.css（線上版）＋server.mjs（改前本地版）。注意 **/tmp 重開機會清**——若部署後要長期回復點，改放 `~/repair-website/_restore_safety/`。

## 既有測試基線（勿誤判）

- `cloud-sync.test.mjs`：15 測 13 敗（新舊版相同，環境問題）。
- `planet-welcome-gift.test.mjs`：3 測 1 敗（`ReferenceError: HabitsCloud is not defined`，測試環境缺 global，非本次改動）。
- 通過：habits-model 59/59、checkin-day 5/5、balance-trial 2/2。
