---
name: supernote-a5x-template
description: 產生 Supernote A5X 可用的筆記模板、日記模板、今日時間盒、鋼筆字練習簿、描紅/米字格練習頁，並自動同步到 OneDrive 的 Supernote/MyStyle。Use when Gary asks to create, update, export, import, sync, or regenerate Supernote A5X templates, daily diary templates, timebox planners, handwriting practice books, MyStyle files, or Supernote-ready PDF/PNG assets.
---

# Supernote A5X Template

## Core Rules

- Use A5X canvas size `1404 x 1872`.
- Prefer grayscale PNG plus single-page or multi-page PDF.
- Keep e-ink contrast readable: black text around `INK=34-42`, grid lines around `LIGHT=188-224`, trace text around `TRACE=178`.
- For diary/timebox templates, put final copies in:
  `/Users/leegary/Library/CloudStorage/OneDrive-TKCY/Supernote/MyStyle`
- Keep original working outputs in:
  `/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/artifacts`
- For daily diary/timebox outputs copied to MyStyle, use this filename:
  `YYYY-MM-DD_當日日記模版.pdf`
- If also copying PNG, use:
  `YYYY-MM-DD_當日日記模版.png`
- Do not delete existing MyStyle files. If a target filename already exists and Gary did not explicitly request replacement, create a versioned filename such as `YYYY-MM-DD_當日日記模版_v2.pdf`.

## Existing Generators

Daily timebox / diary template:

```bash
python3 artifacts/supernote_daily_4d/generate_supernote_daily_4d.py \
  --date YYYY-MM-DD \
  --timebox \
  --sources-json artifacts/supernote_daily_4d/YYYY-MM-DD_sources.json \
  --mascot-image artifacts/supernote_daily_4d/assets/ink_frog_mascot_2026-05-06.png \
  --outdir artifacts/supernote_daily_4d
```

Blank diary/timebox template:

```bash
python3 artifacts/supernote_daily_4d/generate_supernote_daily_4d.py \
  --blank \
  --mascot-image artifacts/supernote_daily_4d/assets/ink_frog_mascot_2026-05-06.png \
  --outdir artifacts/supernote_daily_4d
```

Fetch calendar / Notion sources when Gary asks for a real day plan:

```bash
node artifacts/supernote_daily_4d/fetch_daily_sources.js \
  --date YYYY-MM-DD \
  --out artifacts/supernote_daily_4d/YYYY-MM-DD_sources.json
```

Pen practice book:

```bash
python3 artifacts/supernote_pen_practice/generate_pen_practice.py
```

## MyStyle Sync

After generating a diary/timebox template, copy the PDF into MyStyle automatically. Example:

```bash
cp artifacts/supernote_daily_4d/YYYY-MM-DD_Supernote_A5X_timebox_daily.pdf \
  "/Users/leegary/Library/CloudStorage/OneDrive-TKCY/Supernote/MyStyle/YYYY-MM-DD_當日日記模版.pdf"
```

For blank templates, use:

```bash
cp artifacts/supernote_daily_4d/blank_Supernote_A5X_timebox_daily.pdf \
  "/Users/leegary/Library/CloudStorage/OneDrive-TKCY/Supernote/MyStyle/空白日記模版.pdf"
```

If Gary asks specifically for PNG templates, copy the PNG too.

## Data Policy For Daily Timebox

- Google Calendar sources: include 冠葦行程, 冠葦休假, and 慈光暨附設機構 only when needed.
- 慈光暨附設機構 events should be filtered to `#基金會` unless Gary explicitly asks for other units.
- 冠葦休假 should usually be listed in the right-side all-day/info area, not as a blocking timebox.
- Notion / Things / manual tasks with explicit time ranges go into left-side `本日排程`.
- Non-time-specific tasks go into right-side `待辦事項`.
- When Gary provides manual priorities, preserve their order instead of re-sorting by source.

## Verification

Always run at least:

```bash
python3 -m py_compile artifacts/supernote_daily_4d/generate_supernote_daily_4d.py
file <output.pdf> <output.png>
```

For visual changes, inspect the PNG with `view_image` before final response.

In the final response, provide links to:

- working PDF/PNG under `artifacts`
- MyStyle copy
