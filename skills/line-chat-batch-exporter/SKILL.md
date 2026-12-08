---
name: line-chat-batch-exporter
description: Export one or many LINE for Mac conversations to fail-closed, verified text archives with the local LINE 對話下載器 app or the recorded single-chat fast path. Use for requests to download, export, save, archive, refresh, or batch-backup LINE chat records on this Mac, including calibration, exact-chat verification, 1–3 chat smoke tests, dated archive folders, duplicate-safe naming, and hash-based output checks.
---

# LINE Chat Batch Exporter

Export LINE chats without reading or exposing message bodies. Treat exact chat names and destination folders as runtime inputs. A search query being visible is not proof that LINE opened that chat.

## Choose the fastest route

- Use the native batch app for multiple chats, unattended runs, or any request where reliable collision handling matters.
- Use the recorded single-chat path only when the intended chat is already open in LINE and one direct export is faster than preparing a batch.
- Use Computer Use only when a visible LINE control must be inspected or pressed. Prefer semantic Accessibility targets wherever macOS exposes them.

## Agent-operated execution (default)

The agent is expected to operate the exporter itself after the user authorizes the download. Do not ask the user to press the start button for an ordinary local export.

1. Resolve the canonical exporter before touching the UI: `LINE 對話下載器 修正版驗證6`, bundle identifier `tw.tkcy.line-chat-exporter.validation6-20260810`. If that exact app is absent, stop and report it; never silently substitute a temporary test app, an older validation build, or another bundle identifier.
2. Use the `computer-use` skill's `node_repl` with `@oai/sky`; do not substitute unverified screen automation.
3. Open or raise the repaired exporter window, then fetch a fresh Accessibility tree. Confirm the selected count and the exact intended names before starting.
4. Invoke the semantic `開始下載所選對話` button. If its label is temporarily absent, refresh the tree once; only then use a screenshot-derived coordinate fallback for the same button.
5. After pressing Start, do not immediately inspect the exporter, LINE, Finder, or a screenshot app. A GUI state read can change the foreground app while LINE is opening the next chat. Monitor only the filesystem until the expected file count appears or 60 seconds elapse.
6. Require a newly created dated batch folder and increasing non-empty file count as the primary progress signal. Inspect the exporter UI only after the count completes, file activity stops, or the 60-second deadline expires.
7. If the exporter says a run is active but no new batch folder or file appears and the task is no longer progressing, quit and reopen the same canonical app. Reconfirm the selected names, output root, and `準備就緒`, then retry once in another new batch folder. Do not rebuild or substitute another app for this recovery.
8. Stop and report the exact alert when the app cannot verify LINE foreground, Accessibility, calibration, or the save-panel filename. Never silently hand the start action back to the user.

The only normal hand-off is a macOS Accessibility permission that the agent cannot grant itself. Ask the user to enable that permission once, then resume the same run; do not ask the user to operate the exporter controls.

## Native batch workflow

1. Open and log in to LINE for Mac, then show the Chats tab.
2. Open a build that contains the fail-closed selection and validation gate.
   - Canonical target: `/Users/leegary/Library/CloudStorage/OneDrive-TKCY (2026-6-27 下午3:16)/個人app/line-chat-exporter/Build/LINE 對話下載器 修正版驗證6.app`, bundle identifier `tw.tkcy.line-chat-exporter.validation6-20260810`.
   - `修正版驗證5` was the last successfully smoke-tested build on 2026-08-09, but it is not the current target and must not be selected automatically.
   - `/private/tmp/LineChatExporterFixedTest.app` is a temporary development bundle and must never be used for a real export.
   - Do not use the older formal `Build/LINE 對話下載器.app` for a large batch until it is rebuilt with the repaired source and its stable signing identity.
3. Confirm Accessibility permission is enabled for the exporter.
4. Enter the exact chat names, select one or many, and choose the output folder.
   - Prefer `/Users/leegary/Downloads/LINE 對話匯出` as the formal archive root.
   - Every press of Start must create a fresh `<yyyy.MM.dd>第<N>次存檔` subfolder before exporting any chat. Never save a new run into an earlier batch folder.
   - Keep partial or failed batch folders as evidence unless the user asks to remove them. A retry must use the next numbered folder; never merge new files into a partial batch.
   - The app seeds the user's preset queue once per preset version.
   - Preserve later deselections and deletions; do not reset the queue on launch.
   - When the user says to use the previously defined required list, treat the app's currently selected preset entries as authoritative. Confirm the selected count without printing private chat names.
   - Enter new names one per line. The current parser treats a half-width comma as a separator; rely on the built-in preset for any preset chat whose name contains one.
   - Use complete, uniquely searchable names. Exact duplicate names remain ambiguous and require manual disambiguation.
5. If calibration is missing or stale, open any LINE chat and calibrate exactly two targets in order:
   - The chat-header menu icon.
   - The `儲存聊天` menu item.
   - The exporter must show its calibration prompt before yielding foreground activation to LINE. If calibration reports that LINE did not reach the foreground, use a repaired build; repeatedly clicking is not a valid fix.
   - Recalibrate after a LINE redesign or a major LINE window-size change.
   - The repaired build first adjusts LINE's main window to the preferred `1400×860` size, clamped to the current screen's visible frame. It preserves the window position.
   - If the fixed-size adjustment fails, stop and repair Accessibility or the window state; do not continue with stale coordinates.
6. Before any large run, select only 1–3 chats and finish a smoke test.
   - The app blocks more than three selections until a 1–3 chat run completes successfully.
   - Do not automatically continue to the full list after the smoke test. Obtain explicit confirmation for the large run.
7. Start the selected exports yourself through the exporter button (see **Agent-operated execution**); do not wait for the user to click it. Wait for the completed count.
8. Verify one non-empty, size-stable `.txt` file for every selected chat, then compute SHA-256 hashes.
   - File count must equal requested chat count.
   - Filenames must contain the expected sanitized chat name and sequence number.
   - Hashes must all be distinct. A repeated hash is a duplicate-export warning even when filenames differ.
   - Count only files created in the current batch folder. Never count a manual LINE export or a pre-existing file as app output.

The app writes collision-safe names in this form: `[LINE]<chat>_<yyyyMMdd-HHmmss>_<NN>.txt`.
It creates a subfolder named `<yyyy.MM.dd>第<N>次存檔` inside the chosen output folder, stages each export in `~/Downloads`, and then moves it into that subfolder. Prefer `~/Downloads/LINE 對話匯出` as the formal archive root. An annotated folder such as `（有誤－重複）` still counts when selecting the next number.

Any export error stops the current batch. Record the completed count and exact error, correct the cause, and rerun only a deliberately selected set in a new numbered folder. Do not infer success from an empty or partial numbered folder, and do not count files across multiple batch folders as one successful run.

## Fail-closed identity checks

For each chat, the native app must apply all of these checks:

1. Focus the LINE search field and verify its value exactly equals the requested name.
2. Locate the first visible result row and try its Accessibility press action.
3. If LINE only blurs the search field, do not treat blur as success. Revalidate the unchanged query, LINE foreground state, and visible result bounds, then coordinate-click that result row.
4. Open `儲存聊天`, but before changing any filename, read LINE's untouched suggested filename.
5. Require the suggested filename's conversation name to exactly match the sanitized requested name. On mismatch, cancel the save panel and stop the batch before writing a file.

The save-panel suggested filename is the final identity invariant because LINE's Electron Accessibility tree does not consistently report result-row selection changes.

## Recorded single-chat fast path

1. Keep the intended chat open and bring LINE to the foreground; `Command+Tab` is sufficient when LINE is the previous app.
2. If needed, use `Fn+Down Arrow` (`Page Down`) until the newest visible part of the chat is reached. This is only navigation; it does not start the export.
3. Open the chat-header menu and choose `儲存聊天`.
   - These two LINE Electron controls do not expose stable Accessibility names and may be absent from an event trace.
   - Reuse calibrated window-relative targets. Never hard-code absolute screen coordinates.
4. In the macOS save panel, confirm the destination and filename, then activate `儲存`.
5. If a same-name file exists, avoid overwriting by default. Use a timestamped filename; choose `取代` only when the user explicitly requested replacing the prior export.
6. Verify the resulting file exists, was modified after the export began, is non-empty, and has a stable size. Do not read its contents merely to verify success.

## Stable Accessibility targets

- LINE bundle identifier: `jp.naver.line.mac`.
- Chat-list search: the top-left `AXTextField` in the main LINE window.
- Save panel: title `儲存` or `Save`, or identifier `save-panel`.
- Filename field: identifier `saveAsNameTextField`.
- Destination popup: identifier `where popup`.
- Save button: identifier `OKButton`.
- Duplicate dialog cancel: identifier `action-button-2`.
- Duplicate dialog replace: identifier `action-button-1`; use only with explicit overwrite authority.

## Performance and recovery

- Search exact chat names instead of scrolling the chat list.
- Process exports serially because one LINE window can own only one save panel at a time.
- Poll for the save panel and the output file instead of using long fixed sleeps.
- During a running batch, poll the output folder from the filesystem. Do not bring the exporter, LINE, Finder, iShot, or another overlay app to the foreground until the expected file count appears or the batch times out.
- Continue only after the output file is non-empty and its size is stable.
- Retry the two Electron menu clicks once if the save panel does not appear.
- The app fixes LINE's main window size before calibration and before each chat. It does not force a screen position, so moving the window does not by itself invalidate the ratios.
- Do not start with an ambiguous chat name. Exact duplicate names cannot be disambiguated automatically.
- If the query text is correct but the chat header is unchanged, the result row was not opened. Never continue merely because the search box contains the right text.
- If the result row and chat header are correct but the app reports selection failure, use the repaired guarded-coordinate fallback and retain the save-filename check.
- If `未開啟儲存視窗` appears, recalibrate the menu and `儲存聊天` points for the current LINE window size.
- If `無法確認 LINE 已切到最前方` appears during calibration, the calibration flow is using the old double-activation ordering; use a build that prompts first and activates LINE once.
- If macOS rejects the prebuilt app or Accessibility control fails because its signing identity changed, do not repeatedly ad-hoc re-sign or rebuild it. After one intentional final rebuild, remove the old Accessibility entry and re-add the exact canonical app; toggling the old entry alone may not authorize the new binary. Preserve that authorized build for subsequent runs.

## Privacy and limits

- Do not copy chat message contents into the skill, logs, or summaries.
- Report failed chat names and file metadata only; do not expose message bodies.
- Hash files for duplicate detection without displaying their contents.
- LINE text exports omit media and cannot restore chat history.
- The desktop export contains only messages available to LINE for Mac at export time.
