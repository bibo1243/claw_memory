# Session reference: 2026-10-29 incremental work/life report

## Reusable probe sequence

1. Establish the live Asia/Taipei timestamp and inspect only the newest few output files in every configured cron-output directory. Select the newest file containing a real `## Response`; use its explicit data cutoff when present.
2. In a no-parallel scheduled run, enforce the constraint before the first tool call: do not use `multi_tool_use.parallel`, background processes, or delegation, including for skill loading. Continue serially if an accidental wrapper was used; never expose that execution detail in the report.
3. Gmail: run a broad bounded search plus sender/keyword searches, then fetch only shortlisted messages. Treat search results as threads. Validate each candidate using the fetched message's RFC3339 `Date`/`internalDate` in Asia/Taipei. A thread displayed as new can contain an older root message and must be suppressed when the actual message timestamp is before the cutoff. A self-sent message can still be an actionable work item when it contains work attachments; summarize the attachment purpose without exposing unnecessary personal data.
4. Calendar: call `gog calendar calendars` first, resolve exact IDs for each named calendar, then query each calendar separately with explicit date bounds. For unchanged next-day agenda items, report “本次沒有新增或修改行程” rather than replaying the prior list. Keep stable event IDs internally for deduplication and identify duplicate copies across calendars once in prose.
5. Notes: keep evidence classes separate. Use a locale-safe AppleScript modification-date probe for Apple Notes; query Ainote/Get筆記 with a precise epoch-millisecond window and fetch bodies only for in-window candidates. “Apple Notes 0” does not prove anything about Ainote, and an empty Ainote list does not prove Apple Notes had no changes.
6. Tasks: initialize and inspect the custom task MCP before querying. If the live endpoint returns HTTP 404/invalid backend availability, label the task section “尚無法驗證任務資料” and do not infer that there are no upcoming tasks or substitute another task system.
7. News: when the preferred provider is unavailable, use dated RSS, parse and timezone-normalize `pubDate`, sort explicitly, and choose two distinct recent AI stories. Label feed-level summaries as preliminary when article bodies were not opened.
8. Perform a final live-time check before synthesis. If bounded probes ended before that final endpoint, re-run or extend them; otherwise mark the affected source stale/unverified.

## Report-specific deduplication reminders

- A prior report's Response is a baseline, not merely a timestamp: suppress unchanged email threads, event IDs, task IDs, and previously issued two-days-ahead reminders.
- The next-day agenda is a current-state snapshot, while “new/modified” is an update-time query; report these concepts separately.
- A known event enters the two-day reminder window only once. Repeat only for a real event-detail change or a newly eligible event.
