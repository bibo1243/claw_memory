---
name: notes-system
description: 備忘錄與參考資料管理系統。用於新增、查詢、搜尋備忘錄。當使用者說「記下來」「備忘」「筆記」「記錄這個」「查詢備忘錄」「找之前記的」時使用此技能。支援分類檢索：產品、食譜、工作、健康、財務、聯絡人、其他。
---

# 備忘錄系統

> **平台路由：** 本技能描述的是 Markdown/YAML 備忘錄庫；在 macOS 的 Apple Notes.app 任務請優先使用 `apple-notes` 技能與 `memo` CLI。若 `memo` 不可用，僅以唯讀 AppleScript 查詢 Notes.app 的 `modification date` 作為增量發現 fallback，不要把舊筆記或標題推論成新錄音摘要或待辦。

## 資料結構

所有備忘錄存放在 `/home/node/.openclaw/workspace/notes/` 目錄下。

### 檔案格式

每則備忘錄以 YAML frontmatter + Markdown 內容儲存：

```markdown
---
title: 標題
category: 分類
tags: [標籤1, 標籤2]
created: 2026-02-07
updated: 2026-02-07
---

內容...
```

### 分類 (category)

- `product` - 產品資訊（如精油、保健品、電器說明）
- `recipe` - 食譜、料理筆記
- `work` - 工作相關備忘
- `health` - 健康、醫療資訊
- `finance` - 財務、帳務記錄
- `contact` - 聯絡人資訊
- `reference` - 參考資料
- `other` - 其他

### 檔名規則

`YYYYMMDD-簡短標題.md`，例如：`20260207-貴格精油.md`

## 操作指令

### 新增備忘錄

使用 `scripts/notes.py add` 或直接建立檔案：

```bash
python3 scripts/notes.py add --title "標題" --category "product" --tags "精油,保健" --content "內容"
```

### 列出所有備忘錄

```bash
python3 scripts/notes.py list [--category 分類]
```

### 搜尋備忘錄

```bash
python3 scripts/notes.py search --query "關鍵字"
python3 scripts/notes.py search --category "product"
python3 scripts/notes.py search --tag "精油"
```

### 讀取備忘錄

```bash
python3 scripts/notes.py get --file "20260207-貴格精油.md"
```

## 使用情境

1. **記錄產品資訊**：拍照後請 Pi 記錄產品成分、用法
2. **查詢之前記錄**：「之前記的精油資料」「找產品備忘」
3. **分類瀏覽**：「列出所有產品類備忘」「健康相關的筆記有哪些」
4. **關鍵字搜尋**：「搜尋薰衣草」「找有關圍爐的備忘」

## 排程報告的增量檢查

當備忘錄是跨來源排程報告的一部分時，不能只依筆記標題或 `memo notes` 的列表順序判斷是否有新內容：

1. 先以報告上一個成功資料截點作為 cutoff，並取得目前台北時間。
2. `memo notes` 可用來確認 Notes.app 是否可讀及列出標題，但若輸出沒有修改時間，改用唯讀 AppleScript 遍歷帳號／資料夾／筆記，依 `modification date` 篩選，再只讀取 cutoff 後變更的筆記 body。
3. AppleScript 的 cutoff 應用 `current date` 後逐項設定 `year`、`month`、`day`、`time`，不要解析固定英文日期字串，以免受 macOS 地區設定影響；遇到 shell 對內嵌腳本的特殊字元解析問題，先寫入暫存 `.applescript` 檔再用 `osascript` 執行。
4. 沒有近期修改的筆記，只能結論為「Apple Notes 本次沒有新增或修改」；不可由舊標題推論有新錄音、摘要或待辦。若另一個 AI 筆記／錄音來源未查詢，必須與 Apple Notes 分開標示為未驗證。

## 注意事項

- 圖片無法直接存入備忘錄，但可以記錄圖片的文字內容
- 重要資訊建議加上多個標籤方便日後檢索
