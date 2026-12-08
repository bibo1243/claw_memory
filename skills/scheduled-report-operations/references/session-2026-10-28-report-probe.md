# Session probe: incremental work/life report (2026-10-28)

## Reusable lessons

- **Gmail shortlist → message validation:** use `gog gmail search ... --json --no-input` to collect thread IDs, then fetch only shortlisted IDs with `gog gmail get <id> --json --no-input`. The decoded message text is in the top-level `body`; headers are in top-level `headers`. A work email with a nearly empty body may still carry the actionable content in attachments, so inspect attachment metadata before summarizing it as a data update.
- **Calendar source resolution:** run `gog calendar calendars --json --no-input` first, resolve display names to exact IDs, then query each named calendar separately. `gog calendar events <calendarId> ...` takes the ID positionally; `--all` is useful for discovery but can produce large/truncated output and should not replace exact named-calendar queries.
- **Agenda scope:** for a report executed late in the day, distinguish "today remaining" from the full-day snapshot. Query the next-day agenda separately, and query the two-day preparation window separately; do not present already-ended events as upcoming.
- **Apple Notes fallback:** `memo notes` lists titles but not modification dates. A read-only AppleScript pass using `tell application "Notes" to set xs to every note`, followed by each note's `modification date`, is a compact way to establish recency. Only fetch note bodies after a note passes the cutoff; old titles such as old recordings are not evidence of new recordings.
- **Safe RSS fallback:** when the preferred news provider is unavailable, download RSS to a temporary file first and parse it in a second step. Avoid shell patterns like `curl ... | python3`, which may trigger security scanning. Parse and retain publication timestamp, title, source, and link; label feed-only summaries as preliminary when article pages were not opened.
- **External task app evidence:** a custom task RPC returning HTTP 404 during initialization is an unverified backend state, not an empty task list. Keep the task section explicitly unverified and do not substitute Google Tasks or infer from the app shell.

## Evidence wording

Use concise user-facing wording: "本次沒有新增資料" only when that source was actually queried and returned no in-window changes. If the source was not successfully queried, say "本次未完成驗證" or "資料尚未驗證" instead. Keep implementation errors and stack traces out of the delivered report.
