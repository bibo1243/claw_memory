# AMS Hosting 站點與來源地圖（2026-08-22 查證）

## Firebase 專案：repair-website-20251213-v2

`firebase hosting:sites:list` 實測結果（部分）：

| Site ID | URL |
|---|---|
| repair-website-20251213-v2（預設） | https://repair-website-20251213-v2.web.app |
| tkcy | https://tkcy.web.app |
| tkcy-ai-trial-lab | https://tkcy-ai-trial-lab.web.app |
| tkcy-beitun-room-girls | https://tkcy-beitun-room-girls.web.app |
| habit-snowball | https://habit-snowball.web.app |
| repair-2026-punch / repair-2026-vote | 各自 web.app |

`.firebaserc` 的 default project = repair-website-20251213-v2；根目錄 `firebase.json` 的 `public: "public"`。**沒有** tkcy 專用的 firebase.json —— 部署 tkcy 需從正確來源目錄 + `--site tkcy`。

## 來源候選與狀態（名片資料庫功能事件）

| 目錄 | 內容 | 與線上關係 |
|---|---|---|
| `~/repair-website/public/` | 舊版（無名片功能；本次已手動補入） | md5 曾等於預設站線上版 |
| `~/repair-website/q-villa-deploy/` | 較新：含 `view_business_cards` 按鈕（社資與資深團隊區）、babel preset、performance-membership、auth 加強 | 與 tkcy 線上 8/17 版接近但線上較舊（diff 約 169 行） |
| OneDrive `個人app/repair-website/ams-source/` | 另一份 AMS 原始碼（含 personal-finance） | 未完成比對；可能是 tkcy 真正權威來源 |

## tkcy 線上版特徵（用於指紋比對）

- `<title>慈光基金會資訊管理系統</title>`
- 注入腳本：file://→localhost 轉址、`/shared/babel-react-classic-preset.js`、`/shared/performance-membership.js?v=20260714_performance_sharing2`
- 回應標頭：`cache-control: max-age=3600`、Fastly `x-served-by: cache-sin-*`（驗證時注意 CDN 快取，cache-bust 或等 1 小時）

## 本次（2026-08-22）已上線於預設站的變更

- `public/index.html`：PERMISSIONS 加 `view_business_cards`；「社資與資深團隊」區加按鈕（icon 🪪, href `/business-cards/`, tone violet）；DEFAULT_ROLE_PERMISSIONS 11 處追加
- `public/admin/permissions.html`：同步權限定義與 11 處角色清單
- `public/business-cards/index.html`：自 q-villa-deploy 複製（含 ALLOWED_EMAIL=bibo1243@gmail.com 的閘門邏輯）
- 快照回復點：`.snapshots/*pre_business_cards_20260822*`

## 待辦（未完成）

- 確認 tkcy 權威來源（q-villa-deploy vs OneDrive ams-source）→ 部署到 `--site tkcy`，同樣走 preview → 回讀驗證
