# LINE text-draft skip route

Use this route when a fresh LINE screenshot visibly shows non-empty composer text.

1. Save the screenshot as evidence and identify the open chat title.
2. Run `native-skip-text-draft` with that screenshot and title.
3. Do not stage, copy, clear, save, paste, type, or send. With a verified chat-list focus, send exactly `Tab`, then exactly one `Down`, then take a fresh screenshot of the next chat.
4. Initial recovery exception: only if no top anchor exists, the top of the list is visibly present, and this selected draft is not the first row, run `native-list-focus-point` on this evidence. If and only if it reports `listFocusPoint=true`, use exactly one `line_focus_settle_capture` at that returned header-blank point, then prove on a new screenshot that the draft text and header are unchanged. Send exactly `Tab` with an immediate capture, then exactly `Home` with an immediate capture to establish the first-row anchor. No message content may be selected or copied during this recovery.
5. Continue until the requested number of **captured** chats is reached. Skipped drafts remain separately recorded under `skippedDrafts`.

An attachment/reply preview with an empty composer is not a text draft. Preserve it as `hasDraft=true` and use the ordinary capture route.
