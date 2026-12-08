# Session 2026-11-19: serial incremental report probe

## Durable workflow lessons

- **Gmail work attachment:** For a fresh work email whose body says only “please review,” call `gog gmail thread get <thread-id> --json --no-input`, inspect every `thread.messages[]`, recursively walk `payload.parts[]`, and extract the exact `message.id` plus `payload.parts[].body.attachmentId` for the DOCX/PDF. Download with `gog gmail attachment <message-id> <attachment-id> --out <path> --no-input`; verify the file exists and has nonzero size; then run a real extractor such as `textutil -convert txt -stdout`. Summarize attachment facts only after extraction succeeds.
- **Recording evidence split:** A recording link or audio attachment inside a new email is email evidence, not proof that Apple Notes or Ainote gained a new recording. Report the email-side recording separately; query Apple Notes modification dates and Ainote `/open-model-note/fileList` independently before claiming new note/recording content.
- **Apple Notes recency fallback:** If `memo notes` only lists titles, use a read-only AppleScript traversal of `accounts → folders → notes` and print `modification date` plus `name`. Compare dates to the prior report cutoff before fetching bodies. Old titles named “通話錄音” must not be treated as new recordings.
- **Ainote zero-result interpretation:** The local `/open-model-note/fileList` response can be parsed as `{code, data:[...]}`. Retain the actual `code` and candidate count; a successful list with no post-cutoff `updateTime` supports “no new/modified AI notes,” while an unqueried source must remain “unverified.”
- **Custom task app evidence:** Distinguish the vanity root (`404`) from `/personal-tasks/` shell (`200`) and from the authenticated MCP backend. If the stdio proxy fails during `initialize` with HTTP 404, report task data as unverified—not empty—and do not substitute Google Tasks. Preserve the URL-routing distinction only briefly in the user-facing report.
- **News fallback:** When Tavily credentials are absent, use dated Google News RSS and, when possible, Bing News RSS for candidate cross-checking. Parse and timezone-normalize `pubDate`, sort explicitly, deduplicate by topic, and label summaries as feed-level/preliminary when article bodies were not opened.

## Report-quality notes

- Group repetitive self-sent operational emails (account verification/reset messages) into one item, but surface delivery failures or expiry deadlines as separate action points.
- If a newly received meeting-minutes DOCX contains a concrete deadline, extract and report that deadline even when the calendar event itself is unchanged.
- Keep the next-day agenda snapshot separate from incremental calendar changes and from the two-days-ahead reminder window; suppress unchanged incremental prose but still answer the explicit agenda/reminder request.
