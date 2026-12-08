# Incremental multi-source report evidence ledger

Use this compact ledger for unattended work/life reports that combine Gmail, Google Calendar, notes/recordings, a custom task app, and external news.

## Required order

1. Capture a live Taipei timestamp before any relative-date query.
2. Inspect only the newest few output artifacts in every configured cron-output directory. Select the newest artifact that contains a real `## Response`; ignore failed/error-only/sentinel artifacts.
3. Extract the previous response's explicit data cutoff and stable IDs. Treat that response as the de-duplication baseline, not merely the prior filename timestamp.
4. Probe each source serially when the prompt forbids parallelism. Record one of `verified`, `no new data`, or `unverified` for every requested section.
5. Recheck the live timestamp before synthesis. If it advanced past a source query endpoint, extend or repeat the bounded query.

## Source-specific evidence rules

- **Gmail:** search broadly enough to catch aliases and forwarded work mail, but validate each shortlisted message with the full message `headers.date`/internal timestamp. A thread's displayed search date can represent older or different activity; do not report a thread as new until the fetched message timestamp is inside the increment window. For attachment-only messages, report the attachment as available and keep content summary separate until extraction succeeds.
- **Calendar:** resolve named display calendars to stable IDs, query each separately, retain event IDs, and compare normalized timed intervals across calendars. Duplicate copies in personal and organization calendars are separate evidence records but one user-facing item. A previously unmentioned reminder or habit can reveal a current overlap with a meeting; flag the overlap without claiming the meeting itself changed.
- **Apple Notes/Ainote:** modification-time discovery comes before body retrieval. Empty AppleScript output or an Ainote list containing only pre-cutoff records supports “no new notes/recordings” only when the effective cutoff and returned list were retained. Do not summarize old recordings merely because they are easy to fetch.
- **Custom task app:** a 404/401/backend error is `unverified`, never “no tasks.” Preserve the distinction from verified calendar, notes, or Gmail data. Do not substitute another task system.
- **News:** sort RSS items by parsed publication time in Asia/Taipei, deduplicate story topics, and avoid reusing headlines from the previous response. Prefer credible distinct sources; headline/feed summaries must be labeled preliminary when article bodies were not opened.

## Final response shape

Always deliver the requested report when the user requires one on every run. Include the title, actual Taipei execution time, prior-cutoff-to-current range, and sections in the requested order. For an unchanged section write “本次沒有新增資料” rather than replaying the prior content. For an unverified section state the user-facing consequence and do not infer an empty result. A two-day reminder is a detection result, not a reminder write, unless an external reminder record was actually created.
