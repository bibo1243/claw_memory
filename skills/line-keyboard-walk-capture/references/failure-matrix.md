# Failure matrix

| Symptom | Meaning | Required action |
|---|---|---|
| Clipboard still equals sentinel | `Cmd+C` did not copy the message history | Stop. Do not count the chat. Check safe-edge focus and LINE foreground state. |
| SHA-256 equals a prior chat | Focus did not advance or UI returned to an earlier chat | Stop and invalidate the run. Do not add more Tab or Down presses. |
| Header/list suddenly shows old months or unrelated chats | Navigation focus entered the wrong LINE list or the user interacted | Stop and restart from top in a new directory. |
| User touches keyboard, mouse, or app switcher | External input makes sequence unverifiable | Stop and restart from top. |
| Composer contains unsent text | Current chat has a text draft | Preserve it. Save evidence with `native-skip-text-draft`; do not copy or count it. With verified list focus, navigate exactly `Tab → Down`. Only before the first anchor, when the top is visible but the selected draft is not first, one header-blank click from `native-list-focus-point` may recover list focus after proving the draft is unchanged; then `Tab → Home` establishes the first row. |
| `hasDraft` is true but composer text is empty | Attachment/reply preview exists | Preserve it and use the ordinary capture route; it is not a text-draft skip. |
| `hasDraft` is false | Input box is empty | Navigate with `Tab → Down`; the legacy `Shift+Tab` path leaves focus in the composer on the current LINE build. |
| `native-safe-point` returns `no_unambiguous_separator_band` | A safe message-pane focus cannot be proven | Preserve the fresh screenshot and title, run `native-skip-unsafe-focus` to remove only local staging/sentinel, then navigate exactly `Tab → Down`. Do not guess a coordinate, click a bubble, or count this chat. |
| OCR returns only icons or `__ERR__` | Title was not recognized | Open the saved screenshot and transcribe the header manually. |
| OCR title looks plausible but a personal name is uncertain | Chinese OCR may substitute a valid-looking character | Inspect the contact sheet and original screenshot; do not guess. |
| Node kernel resets | Volatile objects were lost | Use persisted files only for diagnosis. If UI interaction state is uncertain, restart from top. |
| `capture.json` count is short | Capture did not reach the request | Do not build a final archive. |
| Hash count is lower than entry count | Duplicate content exists | Do not build a final archive. |
| A required conversation is missing | A skip or ordering problem remains | Invalidate the run; never silently omit it. |
| Any title has `reviewed: false` | Visual title verification is incomplete | Do not build the final Markdown. |
| CopyLess 2 was originally paused | User preference | Leave it paused. Restore only when this run paused it. |

## Forbidden recovery shortcuts

- Do not click visible left-side rows to “catch up.”
- Do not drag or wheel-scroll the chat list during counted capture.
- Do not retry with extra `Tab` presses or the legacy `Shift+Tab` route.
- Do not use multiple Down presses to compensate for a missed chat.
- Do not merge valid-looking portions from two runs with different list order.
- Do not infer success from 50 files alone; all quality gates must pass.
