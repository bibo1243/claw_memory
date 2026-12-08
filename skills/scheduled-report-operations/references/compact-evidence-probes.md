# Compact Evidence Probes for Incremental Reports

Use this reference when a scheduled report queries Gmail, calendar, notes, a task MCP, and dated news in one run.

## Evidence ledger

Track each requested section as one of:

- `verified`: the compact probe returned the fields needed for the report;
- `no new data`: the source was queried through the live cutoff and no qualifying delta was found;
- `unverified`: the query did not return enough evidence, authentication blocked access, or the tool-call budget ended.

A successful command or a created script is not evidence. Conversely, a compact filtered result *is* evidence even if the original raw JSON was too large to display. Do not downgrade a section to `unverified` merely because the unfiltered response was truncated after a successful local reduction.

## Compact task probe

1. Query the authenticated task MCP read-only endpoint and unwrap the nested JSON response.
2. Capture the full response locally, but print only `taskId`, `title`, `status`, `createdAt`, `updatedAt`, a short notes excerpt, and the next occurrence.
3. Compare `createdAt` and `updatedAt` against the latest successful report's explicit cutoff using timezone-aware timestamps.
4. Convert `nextOccurrenceAt` (often milliseconds since epoch) into the schedule's declared timezone before presenting it.
5. For post-cutoff candidates, inspect task events/revisions. Suppress resource/order-only updates, but never suppress a newly created unfinished task.
6. Report overdue imported tasks as overdue rather than treating them as absent; recommend confirmation or rescheduling.

## Live cutoff discipline

Capture the current Taipei timestamp immediately before source queries and again before finalization when the run is long. If the endpoint advanced beyond a provisional query bound, rerun or extend every time-bounded source query. Use the prior report's explicit data-range end as the lower bound, not only its filename timestamp.

## Dated-news fallback

When the preferred news provider is unavailable, use a public dated RSS feed. Google News RSS is useful for discovery but may be relevance-ranked rather than chronological; parse all returned items, convert `pubDate` to Asia/Taipei, sort explicitly, and deduplicate by story/topic against the prior report. Cross-check the top candidates with a second feed such as Bing News RSS, whose item descriptions can provide a short evidence-backed summary and a direct publisher URL. Label summaries as preliminary when only feed metadata was available.

## Final synthesis rule

Before writing the report, reconcile the compact probe output with the evidence ledger. A discovered new task, event, email, or article must not be summarized as "no new data" or "unverified" when the compact fields are available. If the tool-call cap is reached, stop querying and use only the retained ledger; do not claim that a planned-but-unexecuted probe succeeded.
