# 分享名單資格：MCP 查得到、網站選單卻看不到的帳號（2026-09-06 案例）

## 症狀
bibo1243@gmail.com 在 https://tkcy-personal-tasks.web.app/personal-tasks/ 分享任務時，候選名單找不到 lkjh654@gmail.com。

## 診斷路徑（可重用）
1. stdio proxy 直呼 MCP `list_share_candidates`：該 email **在後端名單內**，但 uid 為 `user-1783932016324`、source `system_admin`；其他 49 人 uid 皆為 28 字元 Firebase Auth ID、source `performance_google_member`。
2. 抓線上 `personal-tasks/app.js`（約 3.1MB），grep `shareDirectory` → `ensureShareDirectoryLoaded`（約 L11606）：讀 Firestore `users`＋`user_bindings` 兩集合 → `PerformanceMembership.buildEligibleShareUsers(state.amsUsers, state.performanceBindings)`。
3. app.js 內找不到 `buildEligibleShareUsers` 定義 → 看 index.html 的 `<script src>` 清單，發現跨子路徑模組 `../shared/performance-membership.js`（部署在網站 `/shared/`，不在 `/personal-tasks/` 下）。

## 資格規則（shared/performance-membership.js，149 行）
`buildEligibleShareUsers` 只收兩種人：
1. `normalizePerformanceBinding`：`user_bindings` 文件具完整 uid/name/email 且非 `@local.invalid` → 分享名單標籤「績效考核 Google 已註冊」。payload 的 `uid` 才是分享身份；文件 auto-ID 只是記錄鍵。
2. `normalizeDeliverableAdmin`：Firestore `users` 中 role=admin，但**排除** uid 符合 `/^user-\d+$/`、`@local.invalid` email、`isTestMode`。

分享 UI（`renderSharePanelContent`）只能從 `state.users` 名單選，無手動輸入 email 備援。uid `user-<數字>` ＝本機管理員合成帳號（從未 Google 登入；數字為建立時間 epoch ms，如 1783932016324 ≈ 2026-07）。

## 結論與解法
- MCP 未套用前端過濾，所以兩邊名單可以不一致；以網站行為為準。
- 分享是綁 Firebase Auth UID；合成帳號無 Google 登入身份，分享過去對方無法登入查看 → 被排除是刻意設計。
- 解法：該帳號在員工績效考核系統用 Google 登入一次 → 寫入 `user_bindings/{firebaseAuthUid}` → 個人任務分享名單即出現。
