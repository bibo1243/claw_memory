# Image Schedule Ingestion Notes

Use this when the user sends a photographed or screenshot schedule and asks to add it to Google Calendar.

## Pattern
1. Load the image with vision/OCR first.
2. Extract the date, each time block, title, and location.
3. If one or more Chinese characters are unclear, do a second visual/OCR pass instead of guessing.
4. Resolve the target year explicitly if the image only shows month/day.
5. Create the events with timezone-aware ISO timestamps.
6. Re-read the calendar window after writing and verify the created events.

## Pitfalls from this session
- OCR may confuse similar Chinese characters in titles and room names.
- A second pass focused on the ambiguous line can reveal the correct text.
- Always confirm the exact room name before writing; do not normalize it unless the user asked.

## Example output shape
- Date: 2026-09-29 (Tue)
- Time blocks: 5
- Verified calendar write: yes
