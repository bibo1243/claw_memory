#!/usr/bin/env python3
"""macOS Vision 本機 OCR：vision_analyze 額度用盡（429）或商品小字辨識時使用。

用法：
    /opt/homebrew/bin/python3.14 ocr_vision.py <圖片路徑>

輸出：由上至下（同行由左至右）排序的文字行，一行一列。

陷阱備忘：
- handler 初始化是 initWithURL_options_(url, None)，不是 initWithURLOptions_。
- boundingBox 原點在左下（y 越大越上方），排序要用 -y 當主鍵。
- 鎖屏狀態下 Vision 可能掛住；先確認畫面解鎖再跑。
"""
import sys

import Vision
from Foundation import NSURL


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: ocr_vision.py <image-path>", file=sys.stderr)
        return 2
    url = NSURL.fileURLWithPath_(sys.argv[1])
    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    request.setRecognitionLanguages_(["zh-Hant", "en-US"])
    request.setUsesLanguageCorrection_(True)

    handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
    ok, error = handler.performRequests_error_([request], None)
    if not ok:
        print(f"Vision OCR failed: {error}", file=sys.stderr)
        return 1

    rows = []
    for obs in request.results():
        candidates = obs.topCandidates_(1)
        if not candidates:
            continue
        box = obs.boundingBox()
        rows.append((box.origin.y, -box.origin.x, candidates[0].string()))
    rows.sort(key=lambda r: (-r[0], r[1]))
    for _, _, text in rows:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
