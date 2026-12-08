---
name: Inbox Event Index
description: 快速查找 `/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/Inbox` 底下事件、信件、會議與附件資料的索引。當使用者詢問 Inbox 內某個事件、日期、會議、主題、人名、附件或「之前放在 Inbox 的資料在哪裡」時使用。
---

# Inbox Event Index

## 目標
提供 Inbox 內所有事件與檔案的快速查找入口，避免每次都重新深度掃描 3000+ 個檔案。

## 索引檔
- 完整機器索引：`references/inbox_event_index.json`
- 人類可讀摘要：`references/inbox_event_summary.md`
- 重建腳本：`scripts/refresh_index.py`

## 使用方式
1. 使用者詢問 Inbox 內資料時，先讀取 `references/inbox_event_summary.md` 判斷可能事件。
2. 若需要精準路徑、檔名、附件或同事件所有檔案，查 `references/inbox_event_index.json`。
3. 查詢時優先用 `rg`：
   - `rg -i "人資|震旦|董事會|組織發展|白梅芳|姿斐" references/inbox_event_summary.md`
   - `rg -i "關鍵字" references/inbox_event_index.json`
4. 若使用者要求更新索引，執行：
   - `/usr/bin/python3 scripts/refresh_index.py`

## 注意
- 此 skill 是索引，不是歸檔規則。若使用者要搬移或整理 Inbox，仍需搭配 `Inbox Organizer`，並遵守其確認流程。
- 索引中的分類與標籤是依路徑、檔名、日期與常見關鍵字推斷，不能取代文件內容審閱。
- 重建索引不會搬移、刪除或修改 Inbox 內原始檔案。
