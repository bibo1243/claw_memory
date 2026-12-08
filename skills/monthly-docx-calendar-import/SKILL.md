---
name: monthly-docx-calendar-import
description: 把 Word 月行事曆（慈光基金會格式）整月匯入 Google 行事曆：解析 docx 表格、單位代碼後綴、衝突比對、批次寫入與回讀驗證。
---

# Word 月行事曆匯入 Google 行事曆

## 來源格式（慈光月行事曆 docx）
- 表格 8 列 × 32 欄：row0=日期(1..N)、row1=星期、row2=兒少之家、row3=少年家園、row4=日期、row5=星期、row6=慈光社區心理諮商所、row7=慈光基金會。每列 = 1 標籤 + 30 天 + 1 空尾欄 → 取 `cells[1:31]`。
- 時間格式：`0900-1200`、`09-12`（=09:00-12:00）、`14-17`、`10:00-12:00`、`0750`(單一時刻)。
- 陷阱：`9/11-9/12` 是日期不是時間；`/(資深同仁)14-17` 是前一標題的續行；`膳務)` 之類殘缺片段需手動對照表補全；括號會被切半要補齊；跨單位列同一場活動要合併（例：兒家列「家務會議0900」＋光列「家務會議(兒家)」）。

## Gary 規則
- **目標行事曆：慈光暨附設機構**（TK id `1383fae5...@group.calendar.google.com`），不是冠葦行程——2026-09 曾誤入冠葦行程後整批搬移，之後直接寫 TK。
- 標題尾端加單位代碼：兒少之家=-兒、少年家園=-少、慈光社區心理諮商所=-諮、慈光基金會=-光；**四單位全到齊（兒少諮光）一律寫「-全」**。
- 預設提醒 2 小時前（popup 120min）；無時段者建整天事件。
- 只開始無結束：結束預設 +1h，備註標註。
- 重複判定：與冠葦行程(primary)＋慈光行事曆語義相同（名稱不同但同人同時段）→ 問 Gary 覆蓋或保留；本次(2026-09)他選「刪既有、用 Word 版重建」。

## 執行流程（腳本在 /tmp/cal9/，可重用）
1. 解析：`unzip docx` → ElementTree 讀 `word/document.xml`（參考 build_v2.py 的 TIME/HOURS/SINGLE regex）。
2. 抓既有：`/opt/homebrew/bin/python3.14 ~/.hermes/skills/productivity/google-workspace/scripts/google_api.py calendar list --start ... --end ... --calendar primary`（**必用 python3.14**，系統 python3 會 TypeError）。慈光 calendar id：`1383fae5b7204ef46d5fd09f338244740bff7449da5f137ea9fdb9a9f0a1d4de@group.calendar.google.com`。
3. 比對衝突 → 向 Gary 報告重複清單並確認處理方式。
4. 批次寫入：`google_api.build_service("calendar","v3")` events().insert；整天事件用 `{"date": d}` 無 dateTime。每筆 description 帶「來源：檔名；原文：<cell原文>」。
5. 回讀驗證：重新 list，比對 (date, summary) 全數存在才算完成；只看 API 回傳 created 不可宣稱成功。

## 已知殘留差異（2026-09 案例）
- 慈光行事曆 9/7(一) 資深團隊支持團體 #全機構 vs Word 9/8 員工支持團體(資深同仁)：日期不一致，未動。
- 慈光行事曆 9/29 整天「督導會議 #全機構」與重建的兩場督導（13:30/15:00）並存：未動。
