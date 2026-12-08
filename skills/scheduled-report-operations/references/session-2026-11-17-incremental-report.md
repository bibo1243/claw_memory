# Session 2026-11-17: serial incremental report probe

## Reusable lessons

- A prior cron artifact may have a `Run Time` later than the current wall clock (for example, a delayed or misordered scheduled output). Prefer the prior Response's explicit data-range end as the baseline; never create a negative interval or move the cutoff forward to the stale artifact timestamp.
- When the user explicitly forbids parallel work, do not use `multi_tool_use.parallel` even for skill loading. Treat this as an operator gate from the first call; continue serially if an accidental wrapper was used, without repeating it.
- Gmail sender/keyword searches return threads. A thread row can look recent while `gog gmail get --format full --json` exposes an older root message. Validate the actual message `headers.date`/`internalDate` before reporting; suppress old bank/security threads that only surfaced because of thread activity.
- For Apple Notes recency checks, an AppleScript date expression using bare `43 * seconds` can fail under macOS coercion. Use minute precision for the cutoff or explicitly coerce seconds, then retain the script exit status and output. Empty output after a successful script is evidence of no changed Apple Notes in that window only.
- Ainote `fileList` should be rerun through a fresh final Taipei cutoff if synthesis starts later than the first probe. A successful `{code:200,data:[]}` supports “no new or modified AI notes/recordings” for that exact interval.
- If the custom personal-task MCP initialize call returns HTTP 404, report the task source as unverified rather than inferring an empty task list. Keep that state separate from calendar, Gmail, Apple Notes, and Ainote evidence.
- For the next-day agenda, report the current exact-calendar state even when event update timestamps predate the increment cutoff if the prior delivered Response did not actually list the event. Label it as a current-state supplemental listing, not as a newly created event.

## Minimal verification ledger

Record: baseline cutoff, live Taipei cutoff, source query end, stable IDs, and one of `verified`, `no new data`, or `unverified`. Before final synthesis, compare the live cutoff with each time-bounded source's end; rerun any stale bounded probe, especially Ainote and Apple Notes. Do not substitute mailbox newsletters for external AI news; use dated RSS/search and mark feed-only summaries as preliminary.
