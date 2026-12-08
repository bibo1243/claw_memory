# Driving GUI Messaging Apps on macOS (WeChat, LINE, Telegram Desktop…)

Sending a file/image to a contact via a native messaging app is a recurring
ask. Check the cheap integration paths BEFORE reaching for UI automation:

| Path | How to check | WeChat (4.x) reality |
|---|---|---|
| AppleScript dictionary | `ls /Applications/<App>.app/Contents/Resources/*.sdef` / `osadecompile` | none |
| Share extension (NSSharingService) | `NSSharingService.sharingServicesForItems_([url])` in pyobjc | not registered |
| URL scheme / CLI | `ls /Applications/<App>.app/Contents/MacOS/`, docs | none |

If all three are empty, UI automation is the only route — which means the
Accessibility/Automation preflight from SKILL.md applies, and the screen must
be unlocked.

## Locked-screen detection (do this first)

```python
from Quartz import CGSessionCopyCurrentDictionary
d = CGSessionCopyCurrentDictionary()
locked = d.get('CGSSessionScreenIsLocked', '0') if d else None
```

If locked: stop and ask the user to unlock. Screenshots only show the lock
screen (`screencapture`/CGDisplayCreateImage succeed but OCR finds nothing),
and every AppleScript `System Events` call hangs until timeout.

## WeChat specifics (macOS 4.x, com.tencent.xinWeChat)

- Direct AppleEvents (`tell application id "com.tencent.xinWeChat" to get name`)
  respond fine even when untrusted — only `System Events` (UI scripting)
  needs the Automation permission. Don't mistake "applescript works" for
  "UI scripting works".
- Files live under `~/Library/Containers/com.tencent.xinWeChat/`.
- Sending to a contact = open app → search box (top-left of sidebar) → type
  contact name → open chat → drag/click attach → pick file → send. Verify
  the recipient name in the chat header before sending.
- Representational messaging (sending on the user's behalf) is an
  always-confirm action under the Computer Use policy: screenshot the staged
  message + recipient and get explicit user OK before the final send.

## Vision fallback when the model's vision endpoint 429s

Local Vision OCR via `/opt/homebrew/bin/python3.14` (pyobjc installed there):

```python
import Vision
from Foundation import NSURL
url = NSURL.fileURLWithPath_(path)
req = Vision.VNRecognizeTextRequest.alloc().init()
req.setRecognitionLanguages_(['zh-Hant','zh-Hans','en-US'])
req.setRecognitionLevel_(1)  # 1 = accurate (int, not str!)
handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
handler.performRequests_error_([req], None)
lines = [o.topCandidates_(1)[0].string() for o in req.results() if o.topCandidates_(1)]
```

Gotchas: `recognitionLanguages` is read-only as an attribute — use
`setRecognitionLanguages_()`; `setRecognitionLevel_()` takes an int, not a
string. Good for OCR (screenshots, text); useless for describing photos.
