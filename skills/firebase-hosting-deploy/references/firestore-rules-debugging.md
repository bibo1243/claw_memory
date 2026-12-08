# 主庫 (default) Firestore Rules：診斷、候選、治理部署 Runbook

情境：AMS 線上功能報「Missing or insufficient permissions」時的完整處理流程。
實戰案例：2026-09-06 tkcy.web.app 權限設置→角色成員管理「綁定/更改角色」失敗。

## 1. 定位寫入路徑（以線上檔為準，不是本地樹）

```bash
curl -sL "https://tkcy.web.app/admin/roles.html" -o /tmp/tkcy-roles.html
grep -n "updateDoc\|setDoc\|deleteDoc\|getDocPath(" /tmp/tkcy-roles.html
```

關鍵認知：**tkcy 線上 UI ≠ ams-source**。ams-source 的 admin 頁已演化成 callable
控制面（`repairAdminQuery`/`repairAdminCommand`，部署於 Cloud Run `api` 服務），
但 tkcy 線上仍是舊版用戶端 SDK 直寫（`users` 集合的 `role`/`linkedEmployeeId`/
`organizationUnit`/自訂屬性/建刪帳號）。修規則前先確認線上頁面實際寫法。

## 2. 查線上現行 rules（firebaserules REST API）

```bash
export CLOUDSDK_PYTHON=$(which python3)
P=repair-website-20251213-v2; TOK=$(gcloud auth print-access-token)
# X-Goog-User-Project 必帶，否則 403 SERVICE_DISABLED（ADC 憑證無 quota project）
# 端點是複數 /rulesets（單數 /ruleset 回 Google 404 頁）
curl -s "https://firebaserules.googleapis.com/v1/projects/$P/releases?pageSize=15" \
  -H "Authorization: Bearer $TOK" -H "X-Goog-User-Project: $P"
```

- **default DB 的 release 名稱是 `cloud.firestore`**（`firestore.googleapis.com/datasources/default` 會 INVALID_ARGUMENT）。named DB 是 `cloud.firestore/<dbId>`。
- ruleset 內容在 `source.files[].content`；用檔名含 `firestore` 過濾——**有些 ruleset 只有 storage.rules**（例：9/5 的 dec2aa3a 是 storage，別誤判為規則變更日）。
- 歷史回歸定位：按 `createTime` 逐一抓 ruleset、比對目標 match block，找出鎖死引入的部署。案例中 8/10 前 `users` 是「任何登入者可寫」，8/30 起硬化成「僅本人自改 name/phone、create 僅自註冊 pending、delete: false」→ 管理功能全滅。
- 已驗證的線上快照：`ams-source/_restore_safety/20260905-before-personal-habits-photo-journal/live-rules/firestore-default.rules`（與 ruleset af38f29b 逐位元組一致）。

## 3. 合約測試 = 設計意圖檔案

判斷「規則拒絕是 bug 還是配套設計」前，先讀 `ams-source/tests/*.contract.test.mjs`。
例：`legacy-user-admin-contract.test.mjs` 記載新版 users.html 必須走 callable、
禁止直寫、以停用取代刪除——證明規則鎖死是刻意設計，但 tkcy 線上舊版頁面沒跟上。

## 4. 候選規則（release-candidates 流程）

1. `release-candidates/<name>-<date>/`：從**線上快照逐位元組複製** firestore.rules（md5 驗證），再打最小補丁——只加不刪。
2. 管理寫入路徑必須掛權限閘：`hasLegacyPermission(appId, "manage_users")`（權限矩陣中僅 admin 持有），絕不回到「任何登入者可寫」。
3. 保護不變量：id/email/uid 不可變、role 必須在 14 個合法角色鍵內、Q Villa 擁有者 `HSBgmqbNC1g0jRUWsp6ruyfmHhk1` 的 role 不可改且帳號不可刪。
4. 測試檔放同目錄 `.test.mjs`，readFile 用 `new URL("./firestore.rules", import.meta.url)`（放子目錄時 `../` 會指錯層）。
5. **規則語法待驗證陷阱**：`data.keys()` 回傳 list 不是 map——`request.resource.data.keys() is map` 恆假，正確寫法是 `request.resource.data is map`。本次候選的 settings/attributes 區塊含此疑點，emulator 測試跑過前不得部署。

## 5. Emulator 測試

```bash
export JAVA_HOME=/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home  # 系統 java -version 說沒有 JRE，但 brew openjdk 在這
cd ams-source
firebase emulators:start --only firestore --project demo-xxx   # 背景跑，等它就緒再測
FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 node --test release-candidates/<name>/xxx.test.mjs
```

- ECONNREFUSED 先確認 emulator 活著與啟動完成；啟動失敗常因 JAVA_HOME 沒設（macOS 系統無 JRE，brew keg 在 `/opt/homebrew/opt/openjdk*/libexec/openjdk.jdk/Contents/Home`）。
- 現成 seed/assertFails 模式參考 `tests/regulations-rules-emulator.test.mjs`。
- 種子要完整模擬線上：使用者檔（role/active/disabled）+ `settings/permissions` 權限矩陣 + 擁有者帳號，否則權限閘函式會因缺文件而全擋。

## 6. 部署閘門（guard）

- 部署 config：`firebase.rules-candidate.json`（predeploy 跑 `node scripts/guard-repair-rules-deploy.mjs`）；回復用 `firebase.rules-rollback.json` → `baseline/rules/`。主 `firebase.json` 沒有 firestore 區塊——正常，rules 不走它。
- guard 要求 `config/rules-release-approval.json`：`approved:true` + approvalId/approvedBy/approvedAt + 三檔 sha256 指紋（firestoreRules/storageRules/firestoreIndexes）。指紋由 `node scripts/guard-repair-rules-deploy.mjs --fingerprints` 計算——**它算的是 ams-source 根目錄三檔**，候選部署前要先把候選同步回根目錄檔案。
- 規則部署不影響 hosting；ruleset 一經 release 即為回復點（記下 ruleset id）。

## 7. 2026-09-06 案例存檔（部署未完成）

- 根因：8/30 規則硬化把 `users` 集合管理路徑全數移除；tkcy 線上舊版 roles/users 頁直寫被拒。
- 候選：`release-candidates/legacy-user-admin-restore-20260906/`（firestore.rules + legacy-user-admin-restore.test.mjs，9 項測試）。
- 卡點：emulator 未成功啟動 → 測試未跑 → 未部署。續作：設 JAVA_HOME 起 emulator → 跑測試（含 §4.5 語法疑點）→ guard approval → candidate 部署 → 線上實測綁定與改角色。
- 回復點：現行 ruleset `af38f29b-c55a-470e-9cdb-06ebe97dda64`（release `cloud.firestore`，2026-09-01 16:09）。
