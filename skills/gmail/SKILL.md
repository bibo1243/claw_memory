---
name: gmail
description: Manage Gmail inbox triage, mailbox search, thread summaries, action extraction, reply drafting, and email forwarding through connected Gmail data. Use when the user wants to inspect a mailbox or thread, search email with Gmail query syntax, summarize messages, extract decisions and follow-ups, prepare replies or forwarded messages, or organize messages with explicit confirmation before send, archive, delete, or label actions.
---

# Gmail

## Overview

Use this skill to turn noisy email threads into clear summaries, action lists, and ready-to-send drafts. Prefer Gmail-native search and read workflows, preserve message context, and avoid changing message state without explicit user intent.

## Preferred Deliverables

- Thread briefs that capture the latest status, decisions, open questions, and next actions.
- Reply or forward drafts that are ready to paste, review, or send.
- Inbox triage lists that group messages by urgency or follow-up state.

## Workflow Skills

| Workflow | Skill |
| --- | --- |
| Inbox triage, urgency ranking, and follow-up detection | [../gmail-inbox-triage/SKILL.md](../gmail-inbox-triage/SKILL.md) |

## Reference Notes

| Task | Reference |
| --- | --- |
| Search planning, refinement, pagination, and body-fetch strategy | [references/search-workflow.md](./references/search-workflow.md) |
| Label application, relabeling, and label-based cleanup | [references/label-actions.md](./references/label-actions.md) |
| Self-delivery requests such as "email me," "send this to me," or automation delivery | [references/self-delivery.md](./references/self-delivery.md) |
| Reply drafting, reply-all decisions, and tone matching | [references/reply-workflow.md](./references/reply-workflow.md) |
| Forwarding, context notes, and intent framing | [references/forward-workflow.md](./references/forward-workflow.md) |
| Triaging forwarded job applications (104人力銀行 + direct) into an interview shortlist | [references/recruitment-triage.md](./references/recruitment-triage.md) |

## Scheduled report and CLI reliability pattern

For unattended cross-service reports that include Gmail:

0. **Honor the report contract first.** If the scheduled prompt requires a report on every run, produce all requested sections even when a source has no new items; explicitly say "本小時沒有新增資料" (or the requested equivalent) rather than suppressing delivery. Keep source failures separate from genuine zero-result findings.

1. Establish the report timezone and exact timestamp before resolving relative windows such as "today" or "the last 2 days".
2. Use `gog gmail search ... --json --no-input` to shortlist messages, then capture stdout and parse it as JSON in a script. Do not rely on a visually displayed one-line CLI result as proof that the payload was empty.
3. Read only the shortlisted messages with `gog gmail get MESSAGE_ID --format full --json --no-input`; preserve sender, date, subject, body, and attachment metadata before summarizing. The JSON shape is FLAT: the decoded full text is the top-level `body` string, `headers` carries from/to/subject/date, and `message` holds id, labelIds, and the raw payload. Do not try to rebuild the body from `message.payload.parts` — parsing the nested payload for the body returns nulls; the body is already decoded at the top level.
4. Prefer targeted searches for work senders, recruitment keywords, meeting/worklog subjects, and named organizations, while explicitly excluding obvious newsletters and automated noise from the action summary.
5. For forwarded recruitment messages, summarize role, candidate, location, relevant experience, availability, and whether an attachment is present. Never reproduce private contact details unless necessary for the requested action.
6. Separate actionable work mail from security/transactional notices. Flag security alerts for review but do not mix them into the work queue.
7. **Secret redaction is mandatory:** security and infrastructure emails may contain passwords, API keys, reset tokens, private links, SSH credentials, or other secrets. Fetch only the minimum fields needed when possible; otherwise redact secrets immediately in the local processing step and never include them in tool-fed summaries, reports, logs, or final responses. Summarize the alert and recommended action without quoting the credential.
8. For incremental scheduled reports, apply the exact cutoff to the fetched message's RFC3339 header/internal date before reporting. A search result that appears new may belong to an older thread or have a displayed timestamp in a different timezone; do not report it until the message-level timestamp is converted to the report timezone and compared with the prior successful report time.
7. When a sender list is long, build the Gmail OR query programmatically and validate that each address is syntactically represented; run a second keyword search for organization/name terms because sender-only searches miss forwarded mail and messages from aliases. If a single giant `from:(...) OR ...` query returns zero or appears malformed, do not treat that as evidence of no mail: fall back to a broad incremental date search, then run smaller sender batches or one query per sender group and merge by message/thread ID.
8. Treat Gmail search results as threads unless the output explicitly proves message-level granularity. Deduplicate overlapping sender and keyword result sets by thread/message ID before counting or summarizing.
9. For incremental scheduled reports, prefer an explicit Gmail date window (`after:`/`before:`) broad enough to include the cutoff boundary, then filter by each message's actual timestamp in the collected JSON. Gmail's relative/date operators are coarse and can include boundary-day messages; never treat a broad search result as new without timestamp comparison against the last successful report.
10. A Gmail search result is thread-oriented: its displayed `date` can reflect thread activity and may disagree with the single message returned by `gmail get`. Treat a candidate as new only after checking the fetched message's RFC3339 `headers.date` or `message.internalDate`; when a multi-message thread still has an ambiguous date, inspect the thread/message-level representation before reporting it as incremental.

10a. In scheduled reports, never use the displayed search timestamp or the shell's local formatting as the final cutoff test. Gmail may return a message whose search date appears inside the window even though its RFC3339 header is outside it, or vice versa because of timezone offsets. Parse `headers.date` into an aware datetime, convert to the report timezone, and compare against the exact prior successful report time. Suppress messages whose thread/subject/content was already covered in the prior report unless there is a genuinely new message, reply, attachment, or user-visible change; this is especially important for recurring salary, review, and notification emails. A thread result can also surface an old sent message merely because the thread had recent activity; after `gmail get`, use the fetched message's own RFC3339 `headers.date`/`internalDate`, not the thread row, before treating it as incremental.
11. For a “last hour” scheduled report, use `newer_than:1h` only as a convenience filter and anchor the final claim to the captured local timestamp; a zero-result query means no matching mail in that window, not no new mail anywhere.
11. With `gog`, timezone formatting is available on search/list commands but not `gog gmail get`; when exact local time matters, read the message's RFC3339/Date header from the full payload and convert that timestamp, rather than trusting the search thread date.
12. For attachment-only work logs, shortlist with `gog gmail get --format full --json --no-input`, download the attachment using its returned `attachmentId` (`gog gmail attachment MESSAGE_ID ATTACHMENT_ID --out PATH --no-input`), then extract the document text locally before summarizing. On macOS, `textutil -convert txt -stdout` can extract both legacy `.doc` and `.docx` attachments. An empty message body does not mean the email has no actionable content; the attachment is the authoritative work-log source. When the attachment contains a trainee/work diary, summarize concrete work performed, observations, reflections, improvement suggestions, and any follow-up that a supervisor may need to review. For large multipart threads, do not paste or inspect the full raw JSON in the conversation: save the response, programmatically retain only message ID, RFC3339 date, headers, filenames, attachment IDs, and a bounded body excerpt; invoke `gog gmail attachment` with the exact machine-extracted attachment ID, then verify the downloaded file type and extracted text before making content claims. If a DOCX work log is readable, summarize its concrete observations, completed fixes, and follow-up monitoring—not merely the email subject or filename.

## Mailbox Analysis Pattern

For mailbox analysis requests such as triage, follow-up detection, topic summaries, cleanup, thread understanding, or "what matters here" questions, use this pattern:

1. Strongly prefer Gmail-native `search_emails` first. Use Gmail query syntax for most mailbox tasks because it gives the model precise control over dates, senders, unread state, attachments, subjects, and exclusions, and `search_emails` returns richer summaries than `search_email_ids` without requiring an extra hop.
2. `search_emails` returns message-level summaries, not thread-grouped results. If several messages look related or a conversation may matter, expand the specific items of interest with `read_email_thread`.
3. Use `tags` only in the connector's expected shape: `list[str]`. Do not pass a single string. Prefer uppercase Gmail system labels when filtering by built-in labels.
4. Label search is supported. Use Gmail query syntax for label-aware search, for example `label:foo`, and use `tags` for built-in/system-label filtering when that is cleaner.
5. Common system labels to use in `tags` include `INBOX`, `STARRED`, `TRASH`, `DRAFT`, `SENT`, `SPAM`, `UNREAD`, and `IMPORTANT`. For All Mail, prefer Gmail query syntax such as `in:anywhere` rather than guessing a tag value.
6. Use Gmail-native `batch_read_email` when you need the body of multiple shortlisted emails, and escalate to `read_email_thread` only when the surrounding conversation changes the answer.
7. Use `search_email_ids` only when the next tool specifically needs message IDs and the richer `search_emails` response would not help you decide what to do.
8. Summarize before writing when the request is ambiguous, and keep analysis separate from actions like send, archive, trash, or label changes unless the user explicitly asked for them.

## Write Safety

- Preserve exact recipients, subject lines, quoted facts, dates, and links from the source thread unless the user asks to change them.
- When drafting a reply, call out any assumptions, missing context, or information that still needs confirmation.
- Treat send, archive, trash, label, and move operations as explicit actions that require clear user intent.
- If a thread has multiple possible recipients or parallel conversations, identify the intended thread before drafting or acting.
- When supporting context such as policy docs, CRM notes, or Slack history is unavailable, do not foreground that limitation unless it materially changes the recommendation. Prefer a draft grounded in the email thread itself, and mention missing internal context only as a brief confidence note when necessary.

## Output Conventions

- Summaries should lead with the latest status, then list decisions, open questions, and action items.
- Inbox triage should use explicit buckets such as urgent, waiting, and FYI when that helps the user scan quickly.
- When ranking urgency or follow-up state, state the search scope and coverage, such as "from the most recent 15 inbox messages" or "from unread inbox messages matching this query."
- When the task depends on whether the user "opened" or ignored email, treat that as an inference from Gmail read state unless the connector exposes stronger engagement data.
- Avoid absolute claims like "the only urgent email" unless the mailbox scan was comprehensive enough to support that conclusion.
- When the result comes from a narrowed search or shortlist, report that confidence and mention what was excluded.
- Draft replies should be concise and ready to paste or send, with greeting, body, and closing when appropriate.
- If a reply depends on missing facts, present a short draft plus a list of unresolved details.
- When multiple emails are involved, reference the sender and timestamp of the message that matters most.
- Avoid repetitive meta-explanations about inaccessible internal sources in normal deliverables. If the user wants provenance, summarize the evidence used; otherwise keep the output focused on the draft, summary, or next action.

## Example Requests

- "Summarize the latest thread with Acme and tell me what I still owe them."
- "Draft a reply that confirms Tuesday works and asks for the final agenda."
- "Go through my unread inbox and group emails into urgent, waiting, and low priority."
- "Prepare a polite follow-up to the recruiter thread if I have not replied yet."

## Light Fallback

If thread or inbox data is missing, say that Gmail access may be unavailable or scoped to the wrong account and ask the user to reconnect or clarify which mailbox or thread should be used.
