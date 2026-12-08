# personal-tasks 分享名單（share directory）缺人 — 排查與補綁定

情境：網站分享視窗看不到某帳號（例如測試帳號），但 MCP `list_share_candidates` 查得到。

## 名單資料流（2026-09-06 線上版查證）

1. 前端 `ensureShareDirectoryLoaded()` 一次讀 Firestore 兩個 collection：
   - `artifacts/default-app-id/public/data/users`（AMS users）
   - `artifacts/default-app-id/public/data/user_bindings`（績效考核 Google 綁定）
2. 兩邊合併後交給 `globalThis.PerformanceMembership.buildEligibleShareUsers()`（檔案：網站根的 `shared/performance-membership.js`，**不在** personal-tasks 子目錄、不在 app.js 內）。
3. 分享視窗（`renderSharePanelContent`）只能從 `state.users` 選，**沒有手動輸入 email 的備援**。

## 過濾規則（performance-membership.js）

`buildEligibleShareUsers(systemUsers, bindings)`：
- `user_bindings` 每筆經 `normalizePerformanceBinding`：uid 取 data.uid || docId、name、email 都必填；排除 `@local.invalid` → 進名單（isPerformanceMember）。
- `users` 只取 `role === "admin"` 且**非** `user-數字` uid、非 `@local.invalid`、非 test mode → 標「系統管理員」。
- 兩者按 uid 合併（binding 蓋 admin），zh-Hant 排序。

MCP 後端 `list_share_candidates` 只做合併、**不做** `user-數字` 排除，所以會多顯示合成管理員帳號 → MCP 查得到 ≠ 網站看得到。

## 排查順序（唯讀優先）

```bash
# 1. Firebase Auth 是否有真實帳號（合成 uid 會是 0 筆）
firebase auth:export /tmp/auth-users.json --project repair-website-20251213-v2
grep -c "<email>" /tmp/auth-users.json

# 2. Firestore 查 users / user_bindings（gcloud ADC token，REST）
TOKEN=$(gcloud auth print-access-token)
BASE="https://firestore.googleapis.com/v1/projects/repair-website-20251213-v2/databases/(default)/documents/artifacts/default-app-id/public/data"
curl -s -H "Authorization: Bearer $TOKEN" "$BASE/users/<uid>"
curl -s -H "Authorization: Bearer $TOKEN" "$BASE/user_bindings/<uid>"   # 404 = 缺綁定
```

診斷結論對照：
- Auth 有真實 uid + `user_bindings/{uid}` 404 → **只缺綁定**，補一筆即解。
- 只有 `user-數字` 合成身份（users 有、Auth 沒有）→ 分享無意義（對方無法登入），正解是幫真實 Google 帳號補綁定，不是改前端過濾。

## 補綁定（可逆：刪文件即還原）

仿既有綁定文件格式（四欄位：email、name、uid、createdAt ISO 字串）：

```bash
NOW=$(date -u +%Y-%m-%dT%H:%M:%S.000Z)
curl -s -X PATCH -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d "{\"fields\":{\"email\":{\"stringValue\":\"<email>\"},\"name\":{\"stringValue\":\"<顯示名>\"},\"uid\":{\"stringValue\":\"<真實uid>\"},\"createdAt\":{\"stringValue\":\"$NOW\"}}}" \
  "$BASE/user_bindings/<真實uid>"
```

name 建議沿用該 uid 在 `users` 集合的 name（一致性；績效系統登入 bootstrap 也讀 user_bindings 的 name）。

## 驗證

1. MCP `list_share_candidates`：總人數 +1，新條目 source=`performance_google_member`。
2. 網站端：已開啟的分頁需重開分享視窗或重新整理（名單有 SHARE_DIRECTORY_REFRESH_TTL 快取）。
3. 收件帳號用 Google 登入個人任務網站，確認看得到共享任務。

## 已知案例

- lkjh654@gmail.com（Gary 測試帳號）：真實 uid `ysoZgKC4nreRjF0QWe6y1tDgsJj1`（users 名「冠葦測試」），2026-09-06 補綁定後名單 50→51。另存在合成 `user-1783932016324`（「李冠葦（系統管理員）」）不在 Firebase Auth，無法登入。
- 「員工績效考核」系統的 admin-bindings 頁面只能**改**綁定姓名、不能新增；綁定文件的唯一常規寫入者是績效系統 Google 登入流程，手動補只能走 Firestore。
