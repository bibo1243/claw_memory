---
name: guanwei-brain
description: 查詢、更新與引用 Gary/李冠葦工作日誌中的重要決策、待追蹤事項、跨日脈絡與主題索引。Use when the user says "冠葦大腦", asks what was decided before, asks for prior work-log context, wants to update the brain after generating a work log, or needs decisions/follow-ups from yesterday/today/future work logs.
---

# 冠葦大腦

## 目標

把每日工作日誌轉成可查詢的「決策與追蹤索引」。不要把全部 Word 內容塞進對話；先查索引，再按需要載入主題檔或每日檔。

## 固定路徑

- Skill 根目錄：`/Users/leegary/.agents/skills/guanwei-brain`
- 工作日誌資料夾：`/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/個人資料夾/工作日誌`
- 總索引：`references/index.md`
- 決策索引：`references/decision-index.jsonl`
- 待追蹤索引：`references/active-followups.md`
- 主題索引：`references/topics/*.md`
- 每日摘要：`references/daily/YYYY-MM-DD.md`
- 匯入腳本：`scripts/ingest_work_logs.py`
- 查詢腳本：`scripts/query_brain.py`

## 查詢流程

1. 先讀 `references/index.md`，看有哪些日期、主題與索引檔。
2. 簡單查詢先跑：

```bash
/usr/bin/python3 /Users/leegary/.agents/skills/guanwei-brain/scripts/query_brain.py "關鍵字"
```

3. 若查詢有明確主題，再讀對應的 `references/topics/*.md`。
4. 若需要原始日期脈絡，再讀 `references/daily/YYYY-MM-DD.md`。
5. 回答時要附上日期、來源檔與目前狀態；若是待追蹤事項，要說清楚下一步。

## 更新流程

每次工作日誌完成或使用者手動修過 Word 後，以「最新正式 Word」為準重建索引。不要讀備份檔。

工作日誌產出流程的固定收尾規則：只要 `Work Log Generator` 已產出、修訂或確認正式工作日誌，就必須立即執行本技能的匯入流程，補充冠葦大腦。這不是選做步驟；除非 Gary 明確要求暫停，否則每次工作日誌完成後都要同步索引。

同步範圍：

- 單日工作日誌：匯入該日最新正式 Word。
- 同次處理昨天、今天、未來或多日工作日誌：匯入所有本次新增或修訂的正式 Word。
- 使用者手動修過 Word：重新匯入該 Word，以手動修訂後內容覆蓋索引判斷。
- 不匯入 `backup`、`備份`、暫存草稿、截圖或網站報告。

```bash
/usr/bin/python3 /Users/leegary/.agents/skills/guanwei-brain/scripts/ingest_work_logs.py \
  "/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/個人資料夾/工作日誌/2026.05.01（五）工作日誌-冠葦.docx"
```

也可以一次匯入多日：

```bash
/usr/bin/python3 /Users/leegary/.agents/skills/guanwei-brain/scripts/ingest_work_logs.py \
  "FILE_A.docx" "FILE_B.docx"
```

更新後檢查：

1. 至少做一次查詢或檢查 `references/index.md` / `references/active-followups.md`。
2. 確認新日誌的重要決策、待追蹤事項、刪除或不列入規則已進索引。
3. 若更新失敗，回覆時需說明失敗原因與尚未同步的檔案。

## 判斷規則

- 最新正式 Word 優先；`backup`、`備份`、`週誌` 預設不作為每日決策來源。
- 若今天日誌刪掉某項，且昨天已有同主題紀錄，索引中保留昨天來源，不在今天重複新增。
- 決策包含：已確認、已建立規則、暫時採用、原則、刪除/不列入、交由誰處理、主管提醒形成的做法。
- 待追蹤包含：需確認、需關閉、需補件、需留意、持續追蹤、活動前再確認、後續提董事會。
- 回答不能把索引當成絕對事實；若內容影響寄信、對外承諾、人事或財務，需回到來源 Word 或每日檔確認。

## 主題檔

- `hr-aurora.md`：震旦、人資、排班、簽核、特休、打卡、班表。
- `line-workflow.md`：LINE 擷取、CopyLess、品質閘門、工作日誌資料來源規則。
- `work-log-rules.md`：工作日誌產出、寄信前確認、去重、Word 修訂原則。
- `admin-operations.md`：行政組、庶務、物資、鑰匙、車輛、活動行程。
- `board-property.md`：董事會、不動產、店面、土地、慈益基金會。
- `care-safety.md`：兒少安全、少家事件、教保風險、主管提醒。
