# Session 2026-11-26: incremental work-and-life report lessons

## Evidence that mattered

- Baseline was the prior successful Response, not merely the prior file timestamp. The prior report explicitly ended at `2026-11-25 17:35:46 +08:00`; current run captured a fresh Taipei timestamp before querying.
- Gmail coarse `after:` results included old/root messages and self-sent payroll threads. Final triage required fetching the full thread and inspecting every `thread.messages[]` entry by message ID and `Date`/`internalDate`. A fresh reply from 林彥秀 confirmed the data and completion of missing-card supplementation; a fresh reply from 林港博 contained concrete correction instructions; a delivery-failure message for 羅如光 required a separate contact-recovery action.
- A forwarded payroll workbook had an empty e-mail body but a readable XLSX attachment. Downloading via a JSON-driven helper (reading `message.id` and `attachments[].attachmentId`) and extracting the workbook with `openpyxl` supported a minimal summary. The report should not expose full rows or sensitive payroll data; retain only action-relevant status such as a leave-of-absence note.
- Apple Notes was checked with a locale-safe temporary AppleScript that assigns `year`, `month`, `day`, and `time` components to a `current date`; no recent Notes were found. Ainote was independently queried through `ainote_api.py` `/open-model-note/fileList` with the exact millisecond cutoff and returned `{code:200,data:[]}`. These are separate evidence claims.
- The personal-task site shell returned HTTP 200 at `/personal-tasks/` while the authenticated stdio MCP initialize returned HTTP 404. This is an unverified backend state, not an empty task list. Keep the task section unverified and do not infer “no upcoming tasks.”
- Calendar display names were resolved with `gog calendar calendars --json`; `gog calendar list` can alias event listing. Named calendars were queried separately by exact ID. Unchanged events should be suppressed from the incremental section, but the next-day agenda snapshot and the two-days-ahead reminder window must still be computed independently.

## Reusable synthesis rule

For a recurring report with both increment and agenda requirements, produce three independent evidence outcomes: (1) post-baseline new/changed source items, (2) current next-full-day agenda, deduped against what was already delivered for that date, and (3) newly entered two-day preparation reminders. Saying “no calendar changes” does not replace the requested next-day snapshot. If the next-day agenda contains only previously reported unchanged events, explicitly say the snapshot is unchanged rather than silently omitting the section.
