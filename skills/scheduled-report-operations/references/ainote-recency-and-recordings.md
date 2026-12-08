# Ainote recency and recording probe

Use this reference when a scheduled report includes Ainote / Read-Write Notes, especially note edits, embedded recordings, or transcription summaries.

## Read-only workflow

1. Capture the live Asia/Taipei cutoff and report endpoint in the evidence ledger.
2. Prefer `GET /open-model-note/fileList` for a time-range request; do not begin with name search or a recursive full listing.
3. Call the request through the installed `shared/scripts/ainote_api.py` wrapper so the local port is resolved and the service health/wake-up path is applied.
4. Pass epoch milliseconds for `startTime` and `endTime`. Parse the response defensively: the successful `data` payload may be a list directly rather than an object containing `items`.
5. Reduce candidates to title, note type, and update time. Fetch `/open-model-note/file/content` only for candidates inside the window; `RECORD` notes are the likely transcription/recording candidates.
6. Summarize only the returned transcription/body text. If `fileList` returns zero candidates, report “本次沒有新增或修改的 AI 筆記／錄音” for that window; do not infer from old note titles or a prior report.

## Evidence boundary

A successful local API exit code proves only that the endpoint responded. Retain the actual candidate count and note metadata before claiming that there were no recordings or no note-derived action items. Keep Ainote evidence separate from Apple Notes, Gmail, Calendar, and the external task app.

## Mac encoding/time pitfalls

Use `python3` (or `$AINOTE_PYTHON`) and the wrapper for all Ainote requests. Keep the cutoff timezone-aware and convert it to epoch milliseconds; do not pass locale-formatted date strings. For Apple Notes fallback probes, construct the AppleScript cutoff by setting date components and use `set time of cutoff to (H * hours + M * minutes)` rather than assigning a bare `seconds` unit.
