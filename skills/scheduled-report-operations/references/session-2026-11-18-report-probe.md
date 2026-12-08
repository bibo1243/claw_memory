# Session 2026-11-18: serial incremental report lessons

## Evidence and workflow lessons

- The previous successful report was the 2026-11-17 17:37 Taipei report. Use its explicit response cutoff, not merely the filesystem modification time, as the incremental baseline.
- A Gmail `after:` search returned self-sent operational mail (`李冠葦 <bibo1243@gmail.com>`) that was still work-relevant: task-island account invitations and password setup. Include it when it contains an actionable deadline, but never reproduce setup URLs, tokens, or passwords.
- For Gmail, always fetch message-level headers/body after thread search. In this run, RFC 2822 dates with `-0800` converted to 2026-11-18 08:20 Taipei, while the thread display date was easy to misread.
- Calendar event-range queries return every event overlapping the requested window, including old all-day events and events updated before the cutoff. Preserve stable event IDs, then separate: (a) true post-cutoff updates, (b) current next-day agenda snapshot, and (c) newly eligible two-day reminders. Do not call every event returned by the window query newly modified.
- The exact-calendar query for tomorrow can legitimately return events whose `updated` timestamps predate the incremental cutoff. If the prior response listed the date only as a two-day reminder but not as the next-day agenda, report the current agenda as a supplemental snapshot, not as newly created events.
- The personal task app has distinct routing/evidence states: root URL HTTP 404, `/personal-tasks/` shell HTTP 200, and the authenticated MCP initialize request may still return HTTP 404. This combination means task data is unverified—not an empty task list. Keep it separate from calendar and other task sources.
- A successful Apple Notes AppleScript with empty output proves only that Apple Notes had no in-window modifications. Ainote must be queried independently; a successful `fileList` response with `data: []` supports no new AI notes/recordings for that exact interval.
- Google News RSS item ordering is not authoritative. Parse publication timestamps, sort in Taipei time, deduplicate by story, and cross-check the selected distinct headlines with a second dated feed such as Bing News RSS.

## Final-report wording

When the custom task backend is unavailable, say that upcoming tasks could not be reliably verified; do not infer “no upcoming tasks.” When a report is required on every run, every section still needs a concise status, including “本次沒有新增資料” where appropriate.
