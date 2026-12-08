# Session 2026-12-07: incremental work-and-life report probe

## Reusable pattern

- Treat the two configured cron output directories as a cross-job baseline pool. Inspect only the newest few files in each, then select the newest artifact that contains a real `## Response` and a delivered report—not merely the newest filename or a failed artifact.
- Use the prior Response's explicit data-range end as the cutoff when present; in this run the prior report established `2026-12-06 17:34 Asia/Taipei`, while the live run timestamp was captured independently.
- For Gmail, run sender-based and keyword/organization searches separately. A large sender query can still be useful, but fetch shortlisted messages individually and validate the message-level `Date` header before summarizing. Report only work-relevant mail; exclude promotions, points notices, and unrelated financial mail even when keyword searches match.
- Calendar reporting has three distinct windows: (1) post-cutoff created/updated events, (2) the next full day as a live current-state snapshot, and (3) the date two days ahead for first-entry preparation reminders. An event can be old/unchanged yet still belong in (2) or newly qualify for (3). Query the named calendars by resolved stable IDs and retain per-calendar provenance.
- Preserve same-time events as a conflict, not a deduplicated list. In the run, two 09:00 meetings overlapped with an all-day warehouse task; the report surfaced the staffing/attendance decision rather than silently merging them.
- Keep Apple Notes, AI-note/recording sources, and the external task app as separate evidence states. A successful zero-result note listing supports “no new notes/recordings” only for that source and interval. A task backend 404/failed initialization means “unverified,” never “no upcoming tasks.”
- For current-news headlines, parse and sort RSS publication timestamps explicitly in Asia/Taipei time, then choose two distinct relevant stories. Label RSS/title-level summaries as preliminary when article bodies were not opened.

## Report shape

Use the exact title `工作與生活報導`, state the live execution time and `上次報導後～本次執行` range, then provide six numbered sections matching the user's requested order. Every section must appear on every run; empty intervals say `本次沒有新增資料`, while unverifiable sources state the user-facing limitation without internal traces.

## Pitfalls

- Do not use the previous report's agenda wording as the next-day agenda; recompute the next full day from live calendar state.
- Do not treat a forwarded work message as old merely because the forwarded original is old; use the received message's own timestamp and summarize the new action/context.
- Do not report a generic `updatedAt`/resource refresh as a task change without a visible title, status, notes, schedule, deadline, or attachment change.
- Do not expose internal CLI errors, stack traces, raw URLs containing tracking tokens, or unnecessary applicant/contact details in the final report.
