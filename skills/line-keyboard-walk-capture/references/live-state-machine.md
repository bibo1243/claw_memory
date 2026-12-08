# Live LINE state machine

Follow this literally. Do not substitute mouse-row clicking, OCR list scrolling, AX offscreen rows, or a homemade loop.

## 1. Preconditions

- LINE bundle identifier: `jp.naver.line.mac`.
- The user has specified a positive count.
- The user agrees not to interact during the counted walk.
- Create a unique directory under an appropriate local runtime folder. The helper refuses an existing directory.
- Do not start OCR, Swift compilation, or document generation in the live capture kernel.

## 2. Bootstrap in `node_repl`

Use an absolute skill path and a cache-busting query so an updated module is not reused from cache:

```js
globalThis.sky = globalThis.sky ?? (await import("@oai/sky")).sky;
const moduleUrl = "file:///Users/leegary/.codex/skills/line-keyboard-walk-capture/scripts/node_repl_capture.mjs?v=" + Date.now();
const { LineKeyboardCapture } = await import(moduleUrl);
globalThis.lineWalk = await LineKeyboardCapture.create({
  sky,
  outputDir: "/ABSOLUTE/UNIQUE/RUNTIME/DIRECTORY",
  requestedCount: 50,
  clipboardSocket: "file:///ABSOLUTE/PRIVATE/BRIDGE/DIRECTORY", // only when direct pbcopy is unavailable
  clipboardToken: "64_HEX_RANDOM_TOKEN_FROM_BRIDGE",
});
nodeRepl.write(JSON.stringify(await lineWalk.status()));
```

Never place a password, chat body, or title list in the code or tool narration.

If direct `pbcopy` is unavailable inside `node_repl`, start `scripts/clipboard_file_bridge.mjs` outside the UI-control kernel with a fresh private directory. Pass its printed file URL and one-time 256-bit token as `clipboardSocket` and `clipboardToken`. Stop the bridge immediately after capture finalization. Never use an unauthenticated TCP bridge.

## 3. Return to and verify the first chat

```js
const prepared = await lineWalk.prepareTop();
nodeRepl.write(JSON.stringify(prepared));
```

`prepareTop()` does the following:

1. Reads the current LINE state and chat-list item count.
2. Clicks the far-right safe message edge using screenshot-relative coordinates.
3. Detects whether the current input box has a draft.
4. Records whether a draft exists, then uses the verified `Tab` route to focus the chat list for either state. The legacy `Shift+Tab` route is invalid for the current LINE build.
5. Presses `Up` `chat_count + 10` times, which saturates at the newest first row. If this LINE version does not expose `chat_count` in Accessibility, presses `Home` once instead.
6. Saves `prepare_top.png`.

Inspect `prepared.screenshot` with `view_image`. Confirm both:

- The left list is at its newest top.
- The selected chat header equals the first visible row.

If not, stop. Do not call `captureBatch()`.

## 4. Capture in visible batches

Prefer batches of 10 so the user receives progress within 60 seconds:

```js
const batch = await lineWalk.captureBatch(10);
nodeRepl.write(JSON.stringify(batch));
```

Repeat until the requested count is reached. `captureBatch()`:

1. Moves from the prior captured chat to the next chat using the prior entry's stored `hasDraft` rule.
2. Saves the selected chat screenshot before changing focus.
3. Clicks only the far-right safe message edge.
4. Detects the current chat's input-box draft state.
5. Writes a unique sentinel to the clipboard.
6. Sends `Cmd+A`, waits, sends `Cmd+C`, and reads the clipboard as strict UTF-8. Invalid UTF-8 fails the run rather than silently substituting characters.
7. Rejects an unchanged sentinel or duplicate SHA-256.
8. Atomically rewrites `capture.json` after that one entry.

After each batch, report only metadata: captured count, unique hashes, draft indexes, and the last screenshot. Do not print message bodies.

## 5. Finalize capture

```js
const verification = await lineWalk.finalize();
nodeRepl.write(JSON.stringify(verification));
```

The helper refuses finalization unless count, indexes, hashes, and screenshot files pass.

## 6. Offline title pipeline

Compile the included Swift tools outside `node_repl`:

```bash
swiftc -O -o /ABSOLUTE/RUNTIME/ocr_titles /Users/leegary/.codex/skills/line-keyboard-walk-capture/scripts/ocr_titles.swift
swiftc -O -o /ABSOLUTE/RUNTIME/make_title_contact_sheets /Users/leegary/.codex/skills/line-keyboard-walk-capture/scripts/make_title_contact_sheets.swift
```

Run OCR and contact-sheet generation. Pass screenshot paths in numeric order:

```bash
/ABSOLUTE/RUNTIME/ocr_titles --output /ABSOLUTE/RUNTIME/titles.raw.tsv /ABSOLUTE/RUNTIME/chat_001.png ...
/ABSOLUTE/RUNTIME/make_title_contact_sheets --output-dir /ABSOLUTE/RUNTIME/title_sheets /ABSOLUTE/RUNTIME/chat_001.png ...
```

Create provisional titles:

```bash
/usr/bin/python3 /Users/leegary/.codex/skills/line-keyboard-walk-capture/scripts/archive.py prepare-titles \
  --capture /ABSOLUTE/RUNTIME/capture.json \
  --ocr /ABSOLUTE/RUNTIME/titles.raw.tsv \
  --output /ABSOLUTE/RUNTIME/titles.json
```

View every contact sheet. Correct OCR mistakes in `titles.json` with `apply_patch`; set `reviewed: true` only after visual confirmation. Pay special attention to personal names, the first Chinese character, parenthetical roles, and rows whose OCR lacks a title.

## 7. Verify and build Markdown

```bash
/usr/bin/python3 /Users/leegary/.codex/skills/line-keyboard-walk-capture/scripts/archive.py verify \
  --capture /ABSOLUTE/RUNTIME/capture.json \
  --expected-count 50

/usr/bin/python3 /Users/leegary/.codex/skills/line-keyboard-walk-capture/scripts/archive.py build \
  --capture /ABSOLUTE/RUNTIME/capture.json \
  --titles /ABSOLUTE/RUNTIME/titles.json \
  --output /ABSOLUTE/FINAL/LINE_前50筆完整對話紀錄.md \
  --expected-count 50 \
  --require-title 桂美
```

Add more `--require-title` arguments for every user-identified must-include conversation.

## 8. User interaction or interruption

If the user presses a key, clicks, scrolls, switches apps, or edits LINE during the counted walk:

1. Stop the current batch.
2. Mark the runtime directory invalid; do not delete it and do not reuse it.
3. Create a new unique runtime directory.
4. Run `prepareTop()` and visually confirm the first chat again.
5. Restart count at 1.

Persisted files protect evidence from kernel failure, but they do not authorize resuming after external UI interaction.
