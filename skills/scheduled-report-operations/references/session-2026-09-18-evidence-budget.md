# Evidence-budget lessons from a multi-source incremental report

Use this reference when a scheduled report spans Gmail, calendars, notes, a task MCP, attachments, and news.

## Observed failure mode

A run can collect useful evidence but still hit the tool-iteration ceiling before completing every requested section. The main causes were:

- Re-reading several already-loaded skills after the workflow had started.
- Printing or fetching very large JSON/full-message payloads instead of reducing them first.
- Opening a full HTML email body that contained tracking links, headers, encoded payloads, and signatures.
- Expanding a task dataset containing long recorder-note text before filtering by `createdAt`/`updatedAt`.
- Deep-diving into an attachment before completing calendar, news, and other required source checks.

## Preferred execution pattern

1. Capture the live Taipei timestamp and the latest successful report cutoff once.
2. Build a compact evidence ledger with one row per requested source: `verified`, `no new data`, or `unverified`.
3. Run bounded, machine-readable probes for every source before enrichment.
4. Reduce each response locally to stable ID, timestamp, title/sender, labels, and an action-bearing snippet.
5. Apply the exact cutoff to source timestamps; coarse Gmail `after:` results are only candidates.
6. Fetch full bodies or attachments only for shortlisted action-bearing items, and extract only the needed fields.
7. Reserve the final tool-call budget for a fresh endpoint check, reconciliation, and synthesis.
8. If the runtime signals the iteration cap, stop tool calls immediately and deliver the evidence ledger truthfully; never present planned queries as completed.

## Gmail-specific caution

`gog gmail search --json` may return a large result set whose displayed `date` is not sufficient evidence of the actual message timestamp. Use the result only for candidate selection, then validate shortlisted candidates with `gog gmail get --format full` and its headers/internal date. Do not print the full JSON body to the user-facing report; HTML newsletters and security notices may contain tracking URLs, authentication headers, encoded bodies, or other irrelevant secrets.

For attachments, use the exact message ID and attachment token returned by the validated message. A manually copied or truncated token can produce an invalid-attachment error; do not guess or retry altered tokens. If extraction has not succeeded, report availability only and mark content review pending.

## Notes and task-MCP caution

For task MCP results, filter by timestamps and status before inspecting `notes`; recorder-note text can be tens of thousands of characters. Treat `updatedAt`-only changes with no revision/event as synchronization noise unless a visible field changed. For Apple Notes, a successful AppleScript with an empty output is evidence of no notes modified after the cutoff, not evidence that old notes are new.
