# Gmail thread and attachment probe

Use this when an incremental scheduled report finds a Gmail thread that appears new or updated but `gog gmail get <id>` may return an older message from the thread.

## Reliable sequence

1. Run a coarse bounded search with `gog gmail search ... --json --no-input`.
2. Preserve each thread ID and compact fields locally; do not rely on the terminal's giant JSON output.
3. For shortlisted work/security/recruitment threads, run:

```bash
GOG_ACCOUNT=<account> gog gmail thread get <threadId> --json --no-input
```

4. Iterate every `thread.messages[]` entry and filter by each message's `internalDate`/`Date` header against the prior successful report's explicit cutoff. A thread can contain messages from several days, and `gog gmail get <threadId>` may expose an older/root message rather than the newest update.
5. Use `gog gmail thread attachments <threadId> --json --no-input` to identify relevant files. Download only an attachment that can change the action summary, then extract it locally. Report attachment filenames and action-bearing facts only; never print attachment IDs or tracking URLs.
6. For forwarded resumes, honor any applicant-imposed restriction on third-party AI processing. Keep the report to minimal role, region, availability/status, and high-level experience facts; omit contact details and avoid candidate suitability judgments.

## Evidence fields to retain

- thread ID and message ID
- sender, subject, message timestamp, and stable labels
- latest message snippet/body-derived action or deadline
- attachment filename/type when material
- whether the item was already present in the prior delivered response

## Common trap

A search result can make an old automated alert look current because its thread has a new message. Conversely, the top-level `get` result can look old even when the thread contains a fresh reminder. Always inspect the thread's complete message list before deciding whether the item is new, repeated, or materially changed.
