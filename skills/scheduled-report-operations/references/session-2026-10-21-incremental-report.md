# Session 2026-10-21: incremental cross-source evidence split

## Durable lessons

- Use the newest few files in each configured cron output directory, choose the newest artifact with a real `## Response`, and use the prior response's explicit data cutoff when available. For this run the valid interval was the prior delivered cutoff through the live Taipei timestamp, not a generic last-hour window.
- Treat the six requested sources as separate evidence ledgers: Gmail, each named calendar, Apple Notes, Ainote/Get筆記, the external task app, and dated external news. A successful probe of one source must not be used to fill another source's result.
- Apple Notes discovery can be done with a read-only `osascript` pass that constructs the cutoff from `current date` components, then compares `modification date`. If shell parsing rejects inline AppleScript, write a temporary `.applescript` file and execute it. “No recent Apple Notes” does not prove “no recent AI Note/recording”; Ainote must be queried separately or marked unverified.
- For the custom task app, a reachable JavaScript shell plus an MCP initialize/API 404 is an evidence boundary. Report task data as unverified, never as an empty task list; do not substitute Google Tasks. A logged-in UI is only a fallback if the task view can be opened and its visible counts/items can be read without mutating controls.
- For Gmail incremental triage, coarse `after:` results include old boundary-day messages and promotional mail. Shortlist, fetch actual message headers/body, filter by the exact timestamp, deduplicate by stable message/thread ID, and summarize recruitment mail minimally when the source includes an applicant no-third-party-AI notice.
- For news, when the preferred provider is unavailable, use a dated public RSS feed, parse and timezone-normalize `pubDate`, sort explicitly, deduplicate stories, and label summaries as feed-level when article bodies were not opened. Never use newsletter subjects as the external-news substitute without saying so.

## Evidence labels for synthesis

Use one of: `verified`, `no new data`, or `unverified`. In the user-facing report, keep the wording concise: “本次沒有新增資料” for a verified empty interval, and “本次未能驗證” when the source was not actually queried or its result was not trustworthy.
