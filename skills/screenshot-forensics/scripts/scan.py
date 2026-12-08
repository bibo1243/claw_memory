#!/usr/bin/env python3
"""Pixel forensics on a screenshot (no vision model needed).

Usage:
  scan.py <image> red                          # locate user's red-pen annotations, clustered by y-band
  scan.py <image> ascii x0 y0 x1 y1 [cols]     # ASCII luminance map of a region (default 150 cols)
  scan.py <image> profile                      # full-width dark bands (borders, dividers) + dark columns
  scan.py <image> segs x0 y0 x1 y1 R G B tol   # row-segments matching a color (shape tracing)
"""
import sys
from PIL import Image
import numpy as np


def load(path):
    img = Image.open(path).convert("RGB")
    return img, img.load(), np.asarray(img.convert("L"))


def find_red(px, w, h):
    # Handwritten Markup pen: saturated warm red/orange, semi-transparent overlaps vary.
    marks = []
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b = px[x, y]
            if r > 200 and (r - max(g, b)) > 80 and g < 130:
                marks.append((x, y))
    if not marks:
        print("no red annotations found")
        return
    from collections import defaultdict
    bands = defaultdict(list)
    for x, y in marks:
        bands[y // 100].append((x, y))
    print(f"red marks: {len(marks)} (step 2 sampling)")
    for k in sorted(bands):
        b = bands[k]
        xs = [p[0] for p in b]
        ys = [p[1] for p in b]
        print(f"  y {k*100}-{k*100+99}: n={len(b)}, x {min(xs)}-{max(xs)}, y {min(ys)}-{max(ys)}")
    print("-> ASCII-trace the union of these bands to read the annotation shape (circle/arrow).")


def ascii_map(a, box, cols=150):
    x0, y0, x1, y1 = box
    c = Image.fromarray(a[y0:y1]).resize((cols, max(8, (y1 - y0) * cols // (x1 - x0) // 2)))
    p = c.load()
    for yy in range(c.height):
        line = ""
        for xx in range(cols):
            v = p[xx, yy]
            line += "@" if v < 90 else ("o" if v < 150 else ("." if v < 215 else " "))
        print(f"{y0 + int(yy * (y1 - y0) / c.height):5d} {line}")


def profile(a):
    h, w = a.shape
    vbands, inb = [], False
    for x in range(w):
        f = (a[:, x] < 100).mean()
        if f > 0.5 and not inb:
            s, inb = x, True
        elif f <= 0.5 and inb:
            vbands.append((s, x - 1))
            inb = False
    if inb:
        vbands.append((s, w - 1))
    hbands, inb = [], False
    for y in range(h):
        f = (a[y, :] < 100).mean()
        if f > 0.5 and not inb:
            s, inb = y, True
        elif f <= 0.5 and inb:
            hbands.append((s, y - 1))
            inb = False
    if inb:
        hbands.append((s, h - 1))
    print("vertical dark bands (x0-x1):", vbands)
    print("horizontal dark bands (y0-y1):", hbands)


def segs(px, box, rgb, tol):
    x0, y0, x1, y1 = box
    R, G, B = rgb
    for y in range(y0, y1, 4):
        row = [x for x in range(x0, x1)
               if abs(px[x, y][0] - R) < tol and abs(px[x, y][1] - G) < tol and abs(px[x, y][2] - B) < tol]
        out = []
        if row:
            s = p = row[0]
            for x in row[1:]:
                if x - p > 4:
                    out.append((s, p))
                    s = x
                p = x
            out.append((s, p))
        if out:
            print(y, out)


if __name__ == "__main__":
    img, px, a = load(sys.argv[1])
    mode = sys.argv[2]
    if mode == "red":
        find_red(px, img.width, img.height)
    elif mode == "ascii":
        box = tuple(int(v) for v in sys.argv[3:7])
        cols = int(sys.argv[7]) if len(sys.argv) > 7 else 150
        ascii_map(a, box, cols)
    elif mode == "profile":
        profile(a)
    elif mode == "segs":
        box = tuple(int(v) for v in sys.argv[3:7])
        rgb = tuple(int(v) for v in sys.argv[7:10])
        tol = int(sys.argv[10]) if len(sys.argv) > 10 else 30
        segs(px, box, rgb, tol)
    else:
        print(__doc__)
