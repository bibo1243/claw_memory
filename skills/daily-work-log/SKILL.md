---
name: 每日工作日誌
description: >-
  Use this when turning end-of-day team reports into a full work log,
  classifying importance/urgency, proposing a priority schedule, and
  preparing items for discussion before writing them into a task system.
---

# 每日工作日誌與優先排程

Use this when synthesizing end-of-day team reports into a work log, classifying items, and proposing a priority schedule before tasks are confirmed into a task system.

## Inputs

Collect for the day (local date of the user):
- Each teammate's work report (what they did, blockers, open threads, suggested follow-ups)
- Any standing watches, calendar hits, or unfinished items already known
- User corrections from the discussion

## Classify every item

Tag each item with:
- **來源組別** (which teammate / function)
- **類型**: 完成 / 進行中 / 待決策 / 風險阻礙 / 資訊備查
- **重要度**: 高 / 中 / 低
- **緊急度**: 高 / 中 / 低
- **是否需進一步評估**: 是 / 否（附一句理由）
- **建議下一步**（一句可執行）

## Produce three artifacts (in this order)

### 1) 今日完整工作日誌
Markdown sections:
- 日期與時區
- 各組回報摘要（按組）
- 已完成
- 進行中
- 待決策 / 需評估
- 風險與阻礙
- 備查資訊

### 2) 近期重要／緊急行程草案
List only high-importance or high-urgency items as a proposed schedule:
- 建議時段或截止
- 負責人／組別
- 依賴與前提
- 若不做的後果（一句）

### 3) 與使用者討論用清單
Ask item-by-item (or grouped) before any external write:
- 哪些要進一步評估？
- 哪些要優先處理？
- 行程如何調整？
- 確認後才進入任務系統的項目清單

## Rules

- Do not invent work that was not reported or observed.
- Prefer discussion and confirmation before creating or updating tasks in any task manager.
- Keep assistant-specific destinations (URLs, project names, teammate ids) out of this skill; the routine supplies those.
- After the user confirms the final task list, hand off to the routine's task-system step.
