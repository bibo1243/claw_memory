---
name: ams-portal-deployment
description: "部署慈光 AMS 入口網站與其子系統（tkcy.web.app）到 Firebase Hosting 的治理流程：多站辨識、權威來源確認、快照回復點、preview 驗證、正式部署與線上回讀。任何涉及 repair-website、tkcy、AMS 選單/按鈕/子系統上線的變更都適用。"
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [firebase, hosting, ams, tkcy, repair-website, deployment, governance]
---

# AMS Portal Deployment（Firebase Hosting 多站治理）

## When to Use

- 使用者要求把某功能／按鈕／子系統「加到網站選項」「上線」「部署」且對象是 AMS 入口網站（截圖常見 tkcy.web.app 或 AMS 系統字樣）
- 任何 `repair-website` 目錄下的 hosting 變更、回切、版本驗證
- 新增入口網站 dashboard 按鈕（含權限矩陣連動）

## 站點與來源地圖（2026-08-22 查證）

詳見 `references/site-map.md`。關鍵事實：

- 專案 `repair-website-20251213-v2` 底下有**多個 hosting sites**（tkcy、repair-website-20251213-v2、tkcy-personal-tasks…）。`firebase deploy` 不帶 `--site` 時只打到預設站。
- **使用者截圖是 tkcy.web.app ≠ 預設站**。tkcy 線上版可能落後原始碼。
- 來源候選：`~/repair-website/q-villa-deploy/`（含最新功能如名片按鈕）與 OneDrive `個人app/repair-website/ams-source/`。**部署前必須先比對線上檔案與各候選來源，確認權威來源**，不可假設 `public/` 就是。

## Mandatory Flow（不可跳）

1. **辨識目標站**：問使用者或從截圖網址列判斷（tkcy.web.app / repair-website-20251213-v2.web.app / 其他）。用 `curl -sI <url>` 的 `last-modified` 與內容雜湊比對來源。
2. **鎖定權威來源**：`firebase hosting:sites:list` + `diff <(curl -s <url>) <候選檔案>`，選最接近線上且含新功能的目錄。不確定時列出差異請使用者裁決。
3. **建回復點**：`./snapshot.sh save <file> <tag>`（repair-website 根目錄），多檔案逐一快照。
4. **最小變更**：只改必要檔案；dashboard 按鈕三處連動見下。
5. **語法驗證**：inline `<script>`（含 JSX/Babel）用 `@babel/standalone` 轉換檢查；`new Function()` 會誤報 JSX，不要用。
6. **Preview channel**：`firebase hosting:channel:create <tag> --expires 1d` → `firebase hosting:channel:deploy <tag>` → `curl` 回讀 `md5` 與本地比對一致才算過。
7. **正式部署**：`firebase deploy --only hosting [--site <site>]`（非預設站必帶 `--site`）。
8. **線上回讀**：對目標網域（不是專案預設網域）curl 驗證功能字串存在、頁面可載入。CDN 有快取（max-age=3600），必要時 cache-bust。

## Dashboard 按鈕新增（三處連動）

以「名片資料庫」為例，`index.html` / `admin/permissions.html` 需同步：

1. `PERMISSIONS` 物件加 `view_<key>: { label, category: 'portal', desc }`
2. `dashboardSections` 對應區塊 actions 加 `(role !== Role.PENDING && hasPermission(...,'view_<key>')) && { key, label, icon, href, tone }`
3. `DEFAULT_ROLE_PERMISSIONS` 各角色權限清單字串尾端追加 `'view_<key>'`（index.html 與 permissions.html 各約 11 處，用 perl 全域替換）
4. Admin 角色 `hasPermission()` 直接回 true，不需列舉。

## Pitfalls

- **部署到預設站≠使用者看到的站**：線上驗證務必打使用者網域，雜湊不一致時先查 `hosting:sites:list`。
- **不要假設 public/ 是權威來源**：tkcy 線上版與 `q-villa-deploy/` 有獨立演化（extra scripts、auth 差異）。
- 未指定 `--site` 的 `firebase deploy` 是常見的「以為部署了但使用者看不到」根因。
- 版權規則檔（.cursor/rules）引用的 `deploy-personal-tasks-firebase`、`personalapp-critical-change-governance` 技能實體不存在於技能庫——治理流程以本技能為準。
