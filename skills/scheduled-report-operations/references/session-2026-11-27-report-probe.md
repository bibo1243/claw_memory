# Session probe: 2026-11-27 work-and-life report

## Reusable findings

- For a report with an explicit no-parallel clause, the operator gate must be applied before the first tool call, including skill loading. Do not use `multi_tool_use.parallel` even for read-only skill lookups; load skills one at a time.
- Gmail sender-search results are thread-oriented. A thread row may show fresh activity while `gog gmail get <thread-id>` returns the old/root message. For incremental reporting, inspect `gog gmail thread get <thread-id>` and use each message's own RFC 2822 `Date` header. In this run, two self-sent overtime threads had old root messages but fresh replies; they were already present in the prior response and were suppressed by stable thread/message identity.
- Work-log emails may have an empty decoded body but useful DOCX attachments. Extract attachment filenames and exact attachment IDs from the saved full-message JSON, download with `gog gmail attachment`, then extract `word/document.xml` locally. Do not infer the attachment's content from the subject alone.
- A Google Cloud budget alert is a work-relevant operational/security-adjacent message: summarize the threshold and recommend reviewing billing, but redact billing-account identifiers and links.
- Locale-safe Apple Notes increment probe: write an AppleScript file, build `cutoff` from `current date` by assigning `year`, `month`, `day`, and `time`, then filter by `modification date` before reading bodies. An empty successful result supports only “Apple Notes has no recent changes.”
- Ainote recency probe: call `open-model-note/fileList` through `shared/scripts/ainote_api.py` with epoch milliseconds and retain the returned candidate list. A successful `data: []` supports “no new/modified AI notes or recordings” for the exact window.
- Custom task-app evidence: distinguish the web shell from the backend. In this run the vanity root returned 404, `/personal-tasks/` returned 200, and the authenticated MCP initialize returned HTTP 404. This is an unverified backend state, not evidence of an empty task list; report it without exposing internal stack traces.
- News freshness fallback: if Tavily credentials are unavailable, use dated Google News RSS, sort by parsed `pubDate` rather than feed order, and cross-check the selected headlines with Bing News RSS. Do not reuse headlines from the prior report.

## Suggested report wording

- Task source: “目前仍無法可靠驗證即將到期的任務；任務頁面可開啟，但任務資料後端未取得有效清單，因此不能判定為沒有任務。”
- Apple Notes/Ainote: keep them as separate evidence lines; never combine an Apple Notes zero-result with an unqueried AI-note source.
