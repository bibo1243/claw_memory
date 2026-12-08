# LINE clipboard focus timing

## Purpose

Use this note for Hermes read-only LINE capture when a chat begins with an existing attachment/reply preview and the composer text is empty.

## Verified timing invariant

1. Preserve the preview as `hasDraft=true`; do not clear it.
2. Save `focus_capture.png`, obtain `native-safe-point`, click exactly once, wait one full second, and save a settled screenshot.
3. Require: unchanged title, empty composer text, preview remains unsent, and no new outgoing message.
4. Stage metadata, set the first local sentinel, then run `Cmd+A` → brief wait → `Cmd+C` and atomically commit.
5. **Between the first copy and the verification copy, do not take a `computer_use` screenshot and do not use any pointer action.** A capture can disturb LINE's focused text-selection context; a second click can open/change a preview.
6. Set the local verify sentinel, run the second `Cmd+A` → brief wait → `Cmd+C`, and require exact equality via `native-verify-unchanged`.
7. Only after equality succeeds, save `focus_verify.png`; verify title and composer state remain unchanged, the preview is still unsent, and no new outgoing message appeared. Then finalize.

## Fail-closed conditions

Stop without retrying the copy pass if either sentinel remains unchanged, copied content differs, the safe-point click introduces a caret/new preview/selection/viewport jump, or the preview is sent. Do not use Escape, Tab, Home, a second click, or a recovery copy pass in that run.
