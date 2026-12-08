# Session probe: 2026-10-31 incremental work-and-life report

## Reusable evidence pattern

- Baseline was the newest successful report across both configured output directories. Use the prior Response's explicit range end (`2026-10-30 17:34:12 Asia/Taipei`) rather than only the output filename.
- Capture the live Taipei timestamp twice: once before probing and once immediately before synthesis. If the second timestamp is later than the query endpoint, rerun or extend every time-bounded source probe before finalizing. In this run, the initial endpoint was 17:30 while the final live time was 17:32:58, so the cutoff had to be reconciled.

## Gmail

- A large sender OR query can be valid but sparse. Pair it with a separate keyword/domain query for organization names, recruitment terms, the user's name, Google, and OpenAI.
- Treat search results as thread candidates. Fetch shortlisted IDs with `gog gmail get --format full --json --no-input` and use the top-level `headers.date`, `headers.from`, `headers.subject`, and decoded top-level `body`. Filter by the exact RFC3339 message date, not the thread display date.
- For long or sensitive messages, reduce locally to a bounded body excerpt and summarize only work-relevant facts. Keep account/security mail separate from ordinary work mail and never quote credentials or reset tokens.

## Calendar

- Resolve exact IDs from `gog calendar calendars --json --no-input`; query each named calendar separately because the events command takes the calendar ID positionally.
- For the next-day agenda, query a bounded local-day window on both named calendars. Preserve event IDs and compare `updated`, start/end, and summary against the prior Response. A pre-existing event with a new `updated` timestamp and changed time is a real calendar modification, even if the series itself is old.
- For two-day preparation reminders, evaluate the event date against the live execution date independently of event creation time. Report only events newly entering the two-day window or events whose details changed.

## Notes and recordings

- Apple Notes recency is best checked read-only with locale-safe AppleScript date components; only read bodies after the modification-date filter identifies candidates.
- Ainote recency uses `GET /open-model-note/fileList?startTime=<epoch_ms>&endTime=<epoch_ms>` through the installed wrapper. Retain the actual `data` list/count before saying there are no new AI notes or recordings. Apple Notes and Ainote are separate evidence states.

## External task app and news

- Verify both the vanity root and the deployed app subpath. A root 404 plus a subpath 200 is routing information, not proof of an empty task list. If the authenticated MCP initialize/query still returns 404, report task data as unverified rather than substituting another task system.
- When Tavily credentials are unavailable, use dated Google News RSS and a second feed such as Bing News RSS. Parse and timezone-normalize `pubDate`, sort explicitly, deduplicate by story/topic, and select two distinct recent AI-agent/LLM items. Do not reuse prior headlines merely because they remain in the feed.
