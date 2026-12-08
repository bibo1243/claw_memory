# OCR fallback without cloud vision (zbar + tesseract + ImageMagick)

Use when `vision_analyze` fails (429 / plan does not include vision model / provider outage). The whole card intake can still complete locally. Confirmed working 2026-08-22 on macOS (Homebrew).

## Toolchain

```bash
brew install zbar          # zbarimg for QR
brew install tesseract     # langs chi_tra / chi_sim / eng already in /opt/homebrew/share/tessdata
magick                     # ImageMagick 7, already present for crops
```

## QR decode

```bash
zbarimg -q --raw /path/to/card.jpg
# exit 4 = no QR found (normal for logo side of a card)
```

- Put decoded URL verbatim into `websites[]`.
- Cross-check decoded account vs printed handle (QR `instagram.com/ms.flower_life` vs printed `ms.flower_life`). Mismatch → user decides.

## Text OCR pipeline

1. Full page first: `tesseract img.jpg out -l chi_tra+eng --psm 3`
2. Small/blurry fields → crop + upscale + gray + normalize, then re-OCR:

```bash
magick img.jpg -crop 960x400+0+200 +repage -resize 300% -colorspace Gray -normalize -sharpen 0x2 crop.jpg
tesseract crop.jpg stdout -l chi_tra --psm 6
```

3. Try multiple psm (3/6/7/11) and chi_tra + chi_sim on crops; agreement across ≥2 passes = confident.
4. Chinese shop names (esp. first 2 chars): require 2+ agreeing passes before showing user — 花若手作 needed 3 tries (化若/花若 flip) before stabilizing.

## Known pitfalls

- `python3` on this Mac is 3.9 (no `gzip.compress(mtimes=)`, no match/case niceties) — use `/opt/homebrew/bin/python3.14` for verification scripts.
- URLs with spaces (e.g. `/2025:12:20. V 1.4版.html`) crash `urllib.request.urlretrieve` — `urllib.parse.quote(path)` first.
- Fastly CDN (`x-served-by`, `x-cache: HIT`) in response headers means you may be reading a cached copy; compare `last-modified` before concluding a deploy didn't land.
- zbar exit code 4 = simply no QR in that image; don't treat as tool failure.
