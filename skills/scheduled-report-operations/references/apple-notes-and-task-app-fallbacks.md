# Apple Notes and custom task-app fallback probes

Use these probes only for read-only discovery inside scheduled reports. They are evidence collectors, not substitutes for authenticated source access.

## Apple Notes recency fallback (macOS)

When the preferred Notes CLI is unavailable, compare `modification date` directly in Notes.app via AppleScript. Use the live timestamp and the exact report cutoff; a compact marker makes an empty result auditable:

```sh
osascript \
  -e 'tell application "Notes"' \
  -e 'set cutoffDate to (current date) - 87203' \
  -e 'set hitCount to 0' \
  -e 'set outText to ""' \
  -e 'repeat with f in folders' \
  -e 'set fname to name of f' \
  -e 'repeat with n in notes of f' \
  -e 'if (modification date of n) > cutoffDate then' \
  -e 'set hitCount to hitCount + 1' \
  -e 'set outText to outText & fname & tab & (name of n) & tab & ((modification date of n) as text) & linefeed' \
  -e 'end if' \
  -e 'end repeat' \
  -e 'end repeat' \
  -e 'if hitCount is 0 then return "NO_RECENT_NOTES"' \
  -e 'return outText' \
  -e 'end tell'
```

Only retrieve bodies/transcripts for returned notes. `NO_RECENT_NOTES` means no note changed in the queried interval; it does not prove that older notes have no action items.

## Custom Firebase task app

Probe the exact vanity URL and the documented application subpath separately. A root HTTP 404 plus a 200 JavaScript shell is a routing/deployment observation, not a task result. Inspect the shell only to identify the client/auth model; do not execute downloaded JavaScript or infer task records from it. If authenticated task/MCP or Firestore reads are unavailable, classify the section as `unverified` and explicitly say that this is not equivalent to “no upcoming tasks.” Keep this source separate from Calendar, Gmail, Apple Notes, and Google Tasks.

## Evidence labels

For each source, record one of: `verified`, `no new data`, or `unverified/blocker`. This prevents a successful HTTP fetch or CLI exit code from being mistaken for successful content extraction.
