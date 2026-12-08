# Session reference: serial incremental work-and-life report (2026-11-23)

## Reusable evidence pattern

- Baseline selection: inspect only the newest few files in both configured cron-output directories, then read the newest artifact containing a real `## Response`; use the prior response's explicit data range as the cutoff rather than blindly using file mtime.
- Gmail: a very large `from:(...) OR ...` query can be sparse or dominated by self-sent drafts. Treat it as a shortlist, then run a separate keyword/organization query (`冠葦`, `慈光`, `慈馨`, `台中市政府`, `Google`, `OpenAI`, recruitment terms) and fetch shortlisted message IDs individually. Validate the actual RFC2822 `headers.date` and use the decoded top-level `body`; do not summarize a draft or HTML shell as if it were a completed external message.
- Calendar: resolve display names to stable IDs with `gog calendar calendars --json`, then query each named calendar separately. Keep three windows distinct: post-cutoff modifications, the next full day agenda, and the event date that has newly entered the two-day preparation window. An unchanged next-day agenda should be stated as unchanged rather than replayed, while newly eligible two-day reminders should still be emitted.
- Notes/recordings: use a locale-safe AppleScript modification-date probe for Apple Notes, and the Ainote `fileList` endpoint with epoch-millisecond bounds for AI notes/recordings. A zero result from each source supports a no-new-data statement only for that source; do not infer from old note titles.
- Personal task app: if the authenticated MCP initialize probe returns HTTP 404, preserve the section as **unverified**. Never convert that into “沒有即將到期任務.”
- News: when Tavily is unavailable or not used, Google News RSS can provide dated candidates; parse and sort `pubDate` in Asia/Taipei and cross-check high-priority stories with Bing News RSS. Label feed-level summaries as preliminary when article bodies were not opened.

## Final-cutoff gate

Capture a fresh Asia/Taipei timestamp immediately before synthesis. If it advances beyond a time-bounded probe's endpoint, rerun or extend that probe (especially Ainote/Notes and any exact-date source) before finalizing. The delivered report should contain only the six requested sections, with “本次沒有新增資料” for empty incremental sections and no internal tool diagnostics.
