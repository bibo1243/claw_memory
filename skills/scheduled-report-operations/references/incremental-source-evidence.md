# Incremental cross-source evidence pattern

Use this compact pattern for recurring reports that combine Gmail, Calendar, Apple Notes, a custom task MCP, and news.

## Boundary and baseline

1. Capture the live timezone-aware execution timestamp first.
2. Inspect only the newest few files in every configured cron-output directory.
3. Select the newest artifact with a real `## Response`; use its explicit response cutoff when present, otherwise its run time.
4. Keep the prior Response as the deduplication ledger. A stable ID already present there wins over timestamp novelty.
5. If any source query was run with an earlier provisional endpoint and the live timestamp advances, extend or rerun that query before finalizing.

## Source probes

- **Gmail:** run sender and keyword searches separately with a coarse date range; deduplicate by message/thread ID; validate shortlisted messages with the full `Date` header and `message.internalDate`. Forwarded resume text may contain an old applicant date even though Gmail received the message during the current increment.
- **Attachments:** use `gog gmail attachment <message-id> <attachment-id> --out <path>` (no `get` subcommand). Extract DOCX/XLSX locally only when it changes an action. Never print workbook credentials or unnecessary PII.
- **Calendar:** list calendars first, resolve exact IDs, query each named calendar independently, and normalize intervals in `Asia/Taipei`. Keep next-day agenda snapshots separate from update-time increment results. A two-day reminder is eligible when the live date first enters the window, even if the event was created earlier.
- **Apple Notes/Ainote:** query modification timestamps before fetching bodies. An empty note-source result does not rule out newly imported recording summaries in a separate task system.
- **Task MCP:** inspect `tools/list` and unwrap `result.content[0].text` as JSON. Use `query_tasks` for discovery, then `get_task_details` for `schedulingV2`; `get_task` or a minimal `pt_rpc.py tasks` pass may omit schedule information. Convert `nextOccurrenceAt` from UTC using the declared schedule timezone. Suppress resource/order-only updates after checking change events or visible field deltas.
- **News:** select by publication time converted to the report timezone, deduplicate by story/topic, and use a dated public RSS fallback if the preferred provider is unavailable. Label feed-only summaries as preliminary.

## Final evidence ledger

Before writing, mark every requested section `verified`, `no new data`, or `unverified`. Do not replace a missing source result with a historical report or an inference from another source. Every recurring report must still include a concise status for empty sections when the user requires delivery on every tick.
