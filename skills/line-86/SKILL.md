---
name: LINE 附件下載（.86 只讀）
description: 要從 .86 的 LINE 聊天室／群組下載某則訊息的附件（docx、pdf、xlsx 等）來讀全文時使用；只讀只存、不發訊息。
---
# 從 .86 LINE 下載附件（只讀）

已驗證：2026-11-11 docx 測試成功；2026-11-19 下載議程 docx 約 6 分鐘完成。

## 前置
1. 用 Shell 加上 .86 的 machineId（09fc1f9b-6e2a-4b6f-bb5e-1ecff9c09685）操作，不碰 max。
2. 先在 /workspace/LINE記錄/<聊天室>/messages.jsonl 用 rg 找出那則檔案訊息，記下檔名、寄件人、時間。同名檔案可能有好幾版，要挑對的時間。
3. 先找有沒有快取：在 .86 跑 `mdfind -name "<關鍵字>"`，以及 `find ~/Downloads ~/line-ax-harvester/tmp -iname "*關鍵字*"`。有的話直接用。
4. 確認沒有走訪程式或 harvester 正在跑：用 `pgrep -fl 'line_fast_keyboard_walk|harvest.py|fetch.py|nianfo'` 查，再看 `~/line-ax-harvester/state/harvest.lock` 裡的 pid 是否還活著。有在跑就等它結束；絕不刪 lock、不殺程序。
5. 避開排程時段，例如每晚 21:10 的念佛通知，要在那之前離開 LINE。
6. LINE 被登出就自動重新登入。密碼絕不印出；遇到手機驗證碼或 PIN 就停下。

## 步驟（重用既有工具，不要另寫）
工具在 .86 的 `~/line-ax-harvester/bin/lineax`，操作說明見 `~/line-ax-harvester/RUNBOOK.md`。
1. 開房：`lineax open --name "<實際顯示名稱>"`，要看到 method=row 表示是從清單點開的。名稱要用 .86 資料庫裡的實際顯示名稱，注意全形和半形括號。開完截圖確認是對的群組；header 偵測有時失敗，所以要以截圖為準。
2. 捲到那則檔案泡泡，用截圖核對檔名、大小和時間。
3. **直接點檔案泡泡上的「另存新檔」按鈕。** 不要用 `lineax menu` 按右鍵：它曾點到 AXSplitGroup，結果選單開在左側清單上，裡面有刪除、檢舉。如果誤開了選單，立刻按 Escape，什麼都不要點。
4. 存檔對話框出現後，用 `lineax save-panel` 存到 `~/line-ax-harvester/tmp/<任務>/`。
5. 回讀檔案大小，確認和泡泡上顯示的一致。
6. 用 CopyToBox（cursor namespace）把檔案複製到 box 的 /workspace/<主題>/。來源路徑必須在 .86 的家目錄底下，不能是 /tmp。
7. 轉成文字：docx 在 box 上用 python-docx 讀（表格也要讀），或在 .86 用 `textutil -convert txt -stdout`；pdf 用 pdftotext。轉好的 .txt 和原檔放在一起。
8. 結束時讓 LINE 閒置，並在 /workspace/共用工作日誌/<當天>.md 追加一筆紀錄。

## 禁止
- 絕不在輸入框打字，不按 Enter 或 Cmd+Enter，也不傳送、刪除、收回、轉傳或檢舉。
- 回報時照檔案原文整理，不補寫檔案裡沒有的內容。檔案內日期和檔名不一致時，要特別標出來。
