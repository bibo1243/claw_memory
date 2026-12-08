# Firebase → 自建 SQLite 後端移植（personal-habits 實錄）

2026-10-02 執行完成、端到端驗證通過的完整路徑。新 app 移植時照此骨架改造。

## 架構

```
瀏覽器 ── Nginx :80 ─┬─ /          → /var/www/personal-habits（靜態）
                      ├─ /api/      → proxy 127.0.0.1:3780（Express + better-sqlite3）
                      └─ /photos/   → alias /opt/personal-habits-server/data/photos/
```

- 後端目錄：`/opt/personal-habits-server/`（systemd unit `personal-habits.service`，User=www-data）
- SQLite：`data/habits.db`（WAL mode），表：`users(uid,email,name,pass_hash)`、`docs(uid,doc_id,json,updated_at)`
- Auth：scrypt 密碼雜湊 + HMAC-SHA256 token（`uid.ts.sig`，90 天過期，timingSafeEqual 驗證）
- TOKEN_SECRET 存 `/opt/personal-habits-server/.env`，systemd unit 注入 Environment

## API 面（對齊 Firestore 語意）

| 端點 | 語意 |
|---|---|
| `POST /api/register` `{email,password,name}` | 建帳號回 token；409 已存在 |
| `POST /api/login` `{email,password}` | 回 `{uid,email,name,token}` |
| `GET /api/state` | `{docs:{docId:{data,updatedAt}}}` 全量（取代 main+journals 兩個 onSnapshot）|
| `GET/PUT/DELETE /api/doc/:docId` | PUT 帶 `expectUpdatedAt` 樂觀鎖；版本不符回 **409** + 原版衝突訊息 |
| `POST /api/photos/:dateKey` | multipart 上傳→磁碟，回 `/photos/...` URL |
| `POST /api/photos/delete` `{url}` | 驗 URL 以 `/photos/<uid>/` 開頭才准刪（防目錄穿越）|

## 前端 app.js 的 12 個觸點（adapter 模式）

1. import 區塊（firebase-app/auth/firestore/storage 4 行）→ `import { HabitsCloud } from "./cloud-adapter.js"`
2. `refreshCloudForMutation`：`getDocFromServer(doc(...))` → `HabitsCloud.getDoc("main")`
3. `commitCloudSnapshot`：`runTransaction` → 兩階段樂觀鎖 PUT（先 journal 後 main，各帶版本戳；409 時重讀指紋比對 baseline 給原版訊息）
4. `persistDashboardSummary`：`setDoc(...,{merge:true})` → GET 後展開合併再 PUT（**函數要改 async**——這裡踩過 `await` 誤置非 async 函數的語法錯，`node --check` 抓到）
5. `getDb()`/`getPhotoStorage()`/`journalCloudRef()` → 回傳 adapter/字串 docId
6. `initFirebase()` → 恆真、`auth = HabitsCloud`
7. `receivePlanetWelcomeGift`：交易 → 先寫收據（鎖）再更新 main.stars
8. `watchCloud`：兩個 `onSnapshot` → 初始 `getState()` + `setInterval(fetchOnce, 20000)` 輪詢；`state.unsub = () => clearInterval(...)`；`cloudMainVersion`/`cloudJournalVersions` 新狀態欄位記版本戳
9. `signIn`：Google popup → **正式 authDialog 雙分頁表單（最終版）**。index.html 加 `<dialog id="authDialog">`：「登入」／「註冊新帳號」兩個 tab（`.auth-tab` 切換＋`data-goto` 底部互跳連結）；登入表單 Email+密碼；註冊表單暱稱(選填)+Email+密碼+確認密碼（前端先驗一致性與長度）。送出中按鈕禁用＋改文字。樣式在 styles.css `#authDialog` 區塊（配 App 奶油色）。勿用 `prompt()`——Gary 明確要求完整註冊介面，退而求其次的「登入失敗即自動註冊」單表單版被他退過一次，直接做雙分頁完整版。
   - 後端 register 回應與 adapter session 都要帶 `name`；adapter `current()` 回 `{uid,email,displayName:s.name}`，`getSignedInUserName()` 讀 displayName → 右上角顯示暱稱。
10. `handleAuthBtn`/listener 內 `signOut(auth)` → `HabitsCloud.logout()`
11. `canUploadJournalPhotos`：去掉 `_storage` 檢查
12. `materializeJournalPhotos`/`deleteJournalPhotoObjects`：`uploadBytes/getDownloadURL/deleteObject` → `HabitsCloud.uploadPhoto/deletePhoto`

## 資料移植

1. uid 查詢：Identity Toolkit `POST /v1/projects/{id}/accounts:lookup`（注意是 `/v1/`，`/admin/v1/` 會 404）
2. Firestore REST：`GET /v1/projects/{id}/databases/{dbId}/documents/users/{uid}/state?pageSize=300`（named database：personal-habits）
3. typed value → plain JSON 轉換器（stringValue/integerValue/mapValue/arrayValue/timestampValue...）
4. `node migrate-import.mjs <uid> export.json` 寫入 SQLite

## Google API 呼叫陷阱（ADC）

- `gcloud auth print-access-token` + Application Default Credentials 打 identitytoolkit/firestore 會報 `PERMISSION_DENIED ... requires a quota project`
- **解法**：加 header `x-goog-user-project: repair-website-20251213-v2` 即通，不用重設 ADC

## 移植後首個真實用戶測試的兩個必炸 bug（都發生過，新 app 移植必查）

1. **舊單帳號白名單沒拆**：原 Firebase 版 app.js 的 auth listener 有 `if (email !== ALLOWED_EMAIL) { signOut... }`（僅開放Gary帳號）。移植後新用戶註冊成功但一登入就被前端強制登出→「名字不顯示」。**移植時 grep `ALLOWED_EMAIL` 全拆**，只允許留在特定帳號專屬邏輯（如贈禮發放）。
2. **新帳號無 main doc**：既有帳號缺 main 是異常要保護（不自動建立），但全新註冊帳號 `GET /api/state` 回 0 docs，會踩進「雲端主資料不存在」錯誤分支。watchCloud 的 applyServer 要加分支：docs 總數為 0 → `normalizeState({})` 產生預設空狀態 → `setDoc("main", empty)` 初始化。注意 applyServer 要改 async；`normalizeState({})` 本身就回完整預設狀態（createDefaultState 補齊所有欄位），不用手拼空物件。
3. **文案殘留**：tooltip「使用 Google 帳號登入」、狀態列「已確認 Firebase 資料」等字串要一併 grep 清掉，使用者會看到。

## 驗證清單

- [ ] `systemctl is-active personal-habits` → active
- [ ] login 回 86 字 token；`GET /api/state` 14 份文件、main 欄位數對
- [ ] 衝突探測：錯誤 `expectUpdatedAt` PUT → 409
- [ ] 註冊新帳號 → login → **測完刪除**（docs+users 兩表）
- [ ] `curl http://IP/app.js | grep -c gstatic.com/firebasejs` → 0
- [ ] 台灣端 `curl -w "%{time_total}s"` 首頁/大 PNG 計時

## 照片移植（Firestore Storage → VPS，已執行完成）

1. 讀 journal docs 的 `photos[]`：每筆有 `storagePath`（`personal-habits/<uid>/journal-photos/<date>/<file>.jpg`）＋ `url`（firebasestorage token URL，可直接 curl 下載，勿需憑證）。
2. 本機下載 → `scp` 上 VPS → 放 `/opt/<app>/data/photos/<uid>/journal-photos/<date>/<file>`，`chown www-data`。
3. Nginx `/photos/` 記得 `^~`（見 SKILL.md 陷阱）。
4. 寫一次性 node 腳本改 docs：`storagePath` 去掉首段 `personal-habits/` 加上 `/photos/` 前綴，`url = storagePath`（相對路徑即可，同源）。
5. 驗證：API 讀回 journal 的 url + 從台灣 curl 照片 200。

## 遺留事實

- 舊 Firebase 版（tkcy.web.app）與新站資料已分岔，不可並用。照片已全數搬完，Firebase 僅餘歷史備份角色。
