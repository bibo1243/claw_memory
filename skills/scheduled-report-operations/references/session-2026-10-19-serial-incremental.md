# Serial incremental report lessons (2026-10-19)

## Scope
A recurring Traditional-Chinese work/life report with an explicit **no parallelism** constraint, cross-job baseline discovery, Gmail, two named calendars, Apple Notes/Ainote, an external task app, and dated AI news.

## Durable workflow lessons

1. **No-parallel means no wrapper concurrency.** Treat `multi_tool_use.parallel` as parallel work even for harmless skill loads or read-only probes. Before the first tool call, establish `NO-PARALLEL = true`; load skills and query sources serially. If a wrapper was accidentally used, do not repeat it; continue serially and keep the delivered report free of tool traces.
2. **Baseline is success-only and recent-file bounded.** Inspect only the newest few files in every configured output directory. A usable baseline must contain a real `## Response`; prefer the response's explicit data cutoff over the file Run Time when the two differ.
3. **Gmail thread freshness requires a thread read.** A search result's displayed date and `messageCount` can change while the root message ID remains the same. For shortlisted threads, fetch the thread and compare each message's RFC3339 `Date`/`internalDate` to the exact cutoff; report a newly arrived reply/message once, not the old root.
4. **Attachments are evidence only after extraction.** A Gmail message with a DOC/DOCX/PDF attachment is not summarized from its filename. Download only action-bearing attachments, extract text, and keep the final report to minimal work facts; redact passwords, reset tokens, URLs with secrets, applicant contact details, and unnecessary personal data.
5. **Security/account emails need a separate urgent bucket.** Self-sent or automated password-reset/security emails may match work keywords. Summarize the event and the recommended verification step without reproducing one-time links or credentials.
6. **Calendar names must be resolved to IDs.** `gog calendar calendars` lists calendar definitions; `gog calendar events <exact-id>` is the bounded event query. Do not confuse an event-list command with calendar discovery. Query each named calendar separately and preserve event IDs for deduplication and duplicate/overlap analysis.
7. **External task-app failure is an evidence boundary.** A successful MCP transport does not imply task data. If initialize/tools/call returns an HTTP/API error, report the task source as unverified and never convert that into “no upcoming tasks”; do not substitute Google Tasks or infer from the web shell.
8. **News fallback must be dated and distinct.** If Tavily is unavailable, use a dated RSS feed, parse and timezone-normalize `pubDate`, exclude stories already present in the previous response, and select two distinct topics rather than two syndications of one story. Mark feed-only summaries as preliminary.
9. **Final cutoff is an acceptance gate.** Capture a fresh Taipei timestamp immediately before synthesis. If it is later than the source endpoint, extend or rerun every bounded time query that could have changed; otherwise mark the source stale/unverified rather than implying full coverage.

## Representative reproduction pattern

- Gmail: coarse `after:/before:` search → shortlist → `gog gmail thread get THREAD_ID` → compare every message timestamp → fetch body/attachment only when action-bearing.
- Calendar: `gog calendar calendars` → resolve `summary` to ID → `gog calendar events CALENDAR_ID --from ... --to ...` for each named calendar.
- Ainote: use the installed wrapper against `/open-model-note/fileList` with epoch-millisecond bounds; a retained `data: []` is evidence for no in-window notes/recordings.
- Task app: initialize proxy, inspect `tools/list`, then call read-only query tools; preserve an explicit unverified state on backend errors.
- News: dated Google News RSS fallback, explicit timestamp sorting, topic deduplication.
