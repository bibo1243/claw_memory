# Session detail: 2026-09-30 incremental work/life report

This is a reusable evidence pattern from a multi-source scheduled report run; it is not a user-facing report.

## Baseline and cutoff

- Inspect only the newest few files in every configured cron-output directory, then read the newest artifact that is both successful and contains a real `## Response`.
- In this run the valid baseline was the 2026-09-29 17:43:53 report. The final live Taipei cutoff was captured again immediately before synthesis (2026-09-30 17:41:42 +08:00).
- A source query run before the final cutoff must be rerun/extended if the cutoff advances; otherwise mark that source stale or unverified.

## Gmail evidence pattern

- Run sender-based and keyword/domain-based Gmail searches separately. When a broad sender query looks sparse, validate representative senders with direct `from:` queries and separately query organization/provider domains.
- For shortlisted threads, use the full message header/internal timestamp, not only `threads[].date`, then fetch the body and attachments only when action-bearing.
- A newly arrived mail may contain only an attachment and an empty top-level body. Download the attachment, probe the file type, extract text locally, and keep “attachment downloaded” separate from “attachment summarized.”
- For recruitment forwards, report only role, broad region, relevant experience, fit caveat, and proposed next action. Do not reproduce contact details or full resumes.
- Keep urgent account-security notices in a separate urgent-review subsection.

## Calendar and reminders

- Query every named calendar by exact ID and preserve event IDs and update timestamps.
- Deduplicate the same event appearing in personal and organization calendars, but call out simultaneous distinct entries as a possible coordination conflict.
- The next-day agenda is a current snapshot; the two-day reminder is a separate window check. An unchanged next-day agenda should be reported as “no new data” rather than copied back into the report.
- Reminder detection is not reminder creation: say that the event was surfaced for preparation unless a write API actually created a reminder.

## Notes and task-app evidence

- Apple Notes recency is determined by `modification date` after a locale-safe AppleScript cutoff. No changed note means no new recording summary or note-derived task; do not infer from older note titles.
- For the custom Firebase task app, inspect the live app shell/app.js for the currently advertised MCP origin, then probe that exact endpoint read-only. A JavaScript shell or HTTP 404/401 at the advertised endpoint is an evidence boundary, not proof of zero tasks. If neither MCP nor an authenticated UI exposes task records, label the section unverified.

## News fallback

- If the preferred news provider lacks credentials, use dated public RSS feeds (Google News RSS plus Bing News RSS when possible), parse and timezone-normalize `pubDate`, sort explicitly, deduplicate stories, and prefer two distinct credible items over the newest duplicated/low-quality result.
- If article bodies were not opened, label the summary as feed-level/preliminary and avoid claims beyond the headline/snippet.

## Tool-budget guard

- Reserve final calls for the cutoff recheck, task verification state, and synthesis. Stop low-priority attachment enrichment once every requested section has verified evidence or an explicit blocker.
