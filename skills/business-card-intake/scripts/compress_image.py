#!/usr/bin/env python3
"""Compress an image to under max_bytes (default 100KB)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image


def compress_image(src: Path, dest: Path, max_bytes: int = 100 * 1024) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    img = Image.open(src)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")

    # Progressive JPEG quality/size search
    quality = 85
    width, height = img.size
    scale = 1.0
    last_size = None

    for _ in range(24):
        work = img
        if scale < 1.0:
            new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
            work = img.resize(new_size, Image.Resampling.LANCZOS)
        work.save(dest, format="JPEG", quality=quality, optimize=True, progressive=True)
        size = dest.stat().st_size
        last_size = size
        if size <= max_bytes:
            return {
                "ok": True,
                "src": str(src),
                "dest": str(dest),
                "bytes": size,
                "max_bytes": max_bytes,
                "quality": quality,
                "scale": round(scale, 3),
                "content_type": "image/jpeg",
            }
        if quality > 40:
            quality -= 5
        else:
            scale *= 0.85
            quality = max(35, quality)

    return {
        "ok": False,
        "error": f"Unable to compress under {max_bytes} bytes (last={last_size})",
        "src": str(src),
        "dest": str(dest),
        "bytes": last_size,
        "max_bytes": max_bytes,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("src")
    parser.add_argument("--out", required=True)
    parser.add_argument("--max-bytes", type=int, default=100 * 1024)
    args = parser.parse_args()
    result = compress_image(Path(args.src), Path(args.out), args.max_bytes)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
