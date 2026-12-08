---
name: audio-transcript-proofreading
description: Proofread course or meeting transcripts against chapter audio using timestamped segments, editable text, and explicit persistence checks.
argument-hint: "[audio/transcript folder or app path]"
allowed-tools: Read, Grep, Glob, Bash
---

# Audio transcript proofreading

## When to use

Use for requests such as “整理逐字稿”, “逐字稿檢查器”, or proofreading timestamped transcript text against one or more recordings. This is for local review and safe app validation; it is not a substitute for speaker-identity verification or permission to publish source recordings.

## Inputs and context

1. Locate the source audio, transcript/source file, formal transcript output, and target app/preview path.
2. Confirm the audio-to-chapter mapping. Default to one audio file per chapter; do not treat a collection of recordings as one continuous chapter unless the user explicitly says so.
3. Preserve originals. Record source duration, segment count, and any existing editor/check-state before changing text.

## Procedure

1. Load the correct chapter audio and transcript. Check duration and first/last timestamp against the source.
2. Navigate representative early, middle, and late segments. Seek by timestamp/text focus and verify the audio lands at the expected segment.
3. Make a small deliberate test edit/check if editing the app, save it, reload, and switch away/back to the chapter. Verify text, current position, and checked state persist.
4. Proofread content in timestamp order. Preserve timestamps and transcript body unless the user asks otherwise. Remove generic diarization labels only when requested.
5. For an unknown speaker, report the original labeled segments/times and mark identity as uncertain. Do not infer “administrative speaker” from short acknowledgements alone.
6. If changing the checker, test row expansion, text-focus seek, keyboard controls while typing, chapter switching, playback controls while scrolling, and reload persistence.
7. If packaging/deploying audio, verify asset size/compression, Hosting/cache behavior, the final deployed URL, and a fresh-browser playback test.

## Efficiency plan

- Start with file inventory and duration/segment counts, then use early/middle/late sampling before full review.
- Keep a per-chapter return note: current segment, changed segments, next segment, blocker.
- Do not re-download/re-encode recordings until size or compatibility is a demonstrated blocker.
- Stop and ask for direction if recordings, transcript text, or chapter mapping disagree materially.

## Pitfalls and fixes

- Symptom: a single audio player is used for multiple chapter transcripts. Cause: chapter boundaries were modeled from text only. Fix: map each audio file to its own chapter and retain independent edit/current-position state.
- Symptom: Space toggles playback while editing text. Cause: global keyboard handler captures typing. Fix: use a non-conflicting shortcut and test with textarea focus.
- Symptom: playback/navigation looks correct but no work is saved. Cause: only interaction was tested. Fix: make a controlled edit/check, reload, and switch chapters to prove persistence.
- Symptom: large MP3 is embedded without validating delivery. Cause: local preview was mistaken for release proof. Fix: assess size/hosting/cache and test the deployed asset in a fresh browser.

## Verification checklist

- [ ] Original audio files remain intact.
- [ ] Each chapter points to the intended audio file.
- [ ] Timestamp seeks work at early, middle, and late samples.
- [ ] Edits/check state/current position persist after reload and chapter switch.
- [ ] Speaker uncertainty is explicitly marked rather than guessed.
- [ ] If released, the production URL and fresh-browser playback were checked.
