---
name: worklog-word-delivery
description: Use when Gary asks to generate, revise, sync, or send a daily work log in Word. Covers Word-vs-Markdown source-of-truth checks, fixed category rules, meeting-item splitting, half-day leave row formatting, source-note subscript verification, and attachment/delivery defaults.
argument-hint: "[worklog-folder]"
disable-model-invocation: true
user-invocable: false
allowed-tools:
  - Read
  - Grep
  - Bash
---

# Worklog Word Delivery

## When to use

Use this when the task involves:
- `工作日誌`, `WorkLog`, a dated daily-log `.docx`, or its paired Markdown draft
- syncing Word and Markdown versions of the same work log
- half-day leave labels such as `上午休` or `上午特休`
- source-note tails like `〔資料來源：...〕`
- sending the finished work log by email

Do not use this for:
- generic meeting minutes that are not daily work logs
- document-only formatting tasks with no Word/Markdown pair

## Inputs and context to gather

1. Identify the active work-log folder and the main files:
   - formal Word file, usually `*.docx`
   - paired Markdown draft, usually `*_WorkLog_Draft.md`
   - related meeting record or source notes if the log is being updated from evidence
2. Check modification times of the Word file and the Markdown draft.
3. If email delivery is requested, confirm whether the formal Word file has already been regenerated from the latest source.
4. If the log includes half-day leave or source-note tails, inspect those exact rows first.
5. If the log includes category rows or multiple meetings, inspect those rows before rewriting content.

## Procedure

1. Determine the source of truth.
   - If the formal Word file is newer than Markdown, reverse-sync from the newest Word into Markdown before further edits.
   - Do not regenerate from stale Markdown over Gary hand-fixed Word content.
2. Apply work-log content updates.
   - Use only the fixed full-width category rows: `基金會總體業務`, `行政組業務`, `行政組-庶務股業務`, `行政組-文書股業務`, `行政組-資訊股業務`, `行政組-膳務股業務`, `財務業務`, `人資業務`, `社資業務`, `衛保業務`, `其他`.
   - If content does not fit the fixed set, put it under `其他`.
   - Do not invent new category labels.
   - Keep normal work items in normal rows.
   - Split meeting-related items by meeting, not by broad theme. `組織發展會議`, `慈光核心主管會議`, `資深會議`, `資深督導會議`, `單位主管會議`, `董事會` and similar meetings each stand alone.
   - Even inside the same top-level category, do not merge one meeting with unrelated follow-up work unless it is clearly the same meeting thread.
   - If Gary specifies `上午休` or `上午特休`, do not bury it in another item’s first sentence.
3. Format half-day leave correctly.
   - Insert a dedicated prompt row immediately after the header and before formal categories.
   - Merge all three columns for that row.
   - Keep only Chinese text such as `上午特休`.
   - Do not add progress text, explanatory sentences, date subscript, or source-note subscript inside that row.
4. Verify the info-line date format.
   - Use ROC year + month/day + weekday, for example `115年05月18日（一）`.
5. Preserve source-note formatting if present.
   - If a content cell ends with `〔資料來源：...〕`, ensure the tail remains subscript in the DOCX XML.
   - Do not rely only on preview, Word appearance, or `textutil`.
6. Regenerate or sync the formal Word file.
   - If hyperlinks or attachment rows are part of the log, confirm they survived the conversion path.
   - If the workflow needs shared attachment links, default to OneDrive / SharePoint links, not Google Drive.
   - For meeting-related work logs, default to exactly two shared links inside the DOCX: `會議紀錄` and `會議所有附件資料夾`.
   - Default shared-link permission to view-only for anyone with the link.
   - Only switch to editable sharing if Gary explicitly asks.
7. If email delivery is requested:
   - Use only the fixed body text the workflow expects.
   - Attach only the newest formal Word file by default.
   - Do not add extra Google Drive, OneDrive, SharePoint, or other cloud links in the email body unless Gary explicitly asks.
   - Do not send if only the skill or draft changed but the formal Word file is not synced.
8. If Gary confirms send:
   - Send only after the latest Word -> Markdown sync is complete.
   - If the workflow uses `guanwei-brain`, update it from the newest formal Word before send.
   - After send succeeds, check whether the dated Inbox folder name should be expanded with the day’s major keywords and rename it if needed.

## Efficiency plan

1. Start with file timestamps and the two main artifacts (`.docx` and `.md`) before reading other sources.
2. Check only the rows affected by:
   - category-row selection
   - meeting splitting
   - half-day leave
   - source-note tails
   - hyperlink/attachment rows
   - post-send Inbox folder naming if delivery is in scope
3. For XML verification, inspect the generated DOCX internals directly instead of repeated visual previews.
4. Stop once the newest Word file, the newest Markdown file, and the delivery package all agree.

## Pitfalls and fixes

- Symptom: Gary’s hand edits disappear after regeneration.
  - Likely cause: stale Markdown was treated as source of truth.
  - Fix: reverse-sync from the newer Word file first.

- Symptom: `上午特休` appears as part of another work item.
  - Likely cause: leave info was written into the content cell instead of its own merged row.
  - Fix: move it to a standalone merged row after the header.

- Symptom: the generated log uses a new freeform category row or mixes several meetings together.
  - Likely cause: the rewrite followed the source narrative instead of the fixed work-log schema.
  - Fix: remap rows to the approved fixed category set and split each meeting into its own item.

- Symptom: `〔資料來源：...〕` looks small in preview but later loses formatting.
  - Likely cause: visual inspection only.
  - Fix: inspect DOCX XML for `w:vertAlign="subscript"`.

- Symptom: attachment rows lose hyperlinks or flatten into plain text.
  - Likely cause: the Word <-> Markdown conversion path dropped hyperlink markup.
  - Fix: restore the text source with preserved hyperlink markup, rebuild the DOCX, and run a smaller test to isolate the failing conversion step.

- Symptom: the meeting section contains too many cloud links.
  - Likely cause: every supporting file was linked separately.
  - Fix: collapse to the validated two-link pattern: `會議紀錄` and `會議所有附件資料夾`.

- Symptom: the email includes a cloud link or references an unsynced draft.
  - Likely cause: send step was treated separately from final Word regeneration.
  - Fix: regenerate the formal Word file first, then send only that attachment with the fixed body text.

- Symptom: OneDrive/SharePoint overwrite fails with `resourceLocked`.
  - Likely cause: the cloud copy is still locked remotely.
  - Fix: preserve the local latest Word, continue the sync/send workflow from that file, and retry cloud overwrite separately if needed.

- Symptom: send completes but the day folder still looks unfinished.
  - Likely cause: post-send housekeeping stopped at email delivery.
  - Fix: rename the dated Inbox folder to include the major completed work keywords after successful send.

## Verification checklist

- The newest source of truth was identified from actual file modification times.
- If Word was newer, Markdown was reverse-synced before editing.
- Full-width category rows use only the approved fixed set, or `其他` when nothing fits.
- Meeting-related items are split by meeting rather than merged into a broad combined row.
- The info-line date includes weekday, for example `115年05月18日（一）`.
- Any `上午休` or `上午特休` entry is a dedicated merged three-column row after the header.
- Any `〔資料來源：...〕` tail still has `w:vertAlign="subscript"` in the DOCX XML.
- Hyperlink or attachment rows still contain the expected links after regeneration.
- Meeting-related attachment rows use only the expected two-link pattern when links are needed.
- If shared attachment links were needed, they defaulted to OneDrive / SharePoint with view access unless Gary asked otherwise.
- If email delivery is in scope, only the newest formal Word file is attached and no cloud links were added by default.
- If email delivery completed, `guanwei-brain` was updated when required and the dated Inbox folder name was checked for keyword rename.
