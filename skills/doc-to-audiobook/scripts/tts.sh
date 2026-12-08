#!/bin/bash
# 用法: tts.sh <input.txt> [output.mp3] [voice] [rate] [pitch]
# 例:   tts.sh 文稿.txt 輸出.mp3 zh-CN-YunjianNeural -8% +2Hz
set -e
IN="$1"; OUT="${2:-${IN%.txt}.mp3}"; VOICE="${3:-zh-CN-XiaoxiaoNeural}"; RATE="${4:--8%}"; PITCH="${5:-+2Hz}"
EDGE=/Users/leegary/.hermes/hermes-agent/venv/bin/edge-tts
"$EDGE" --voice "$VOICE" --rate="$RATE" --pitch="$PITCH" -f "$IN" --write-media "$OUT"
echo "DONE $OUT"
afinfo "$OUT" | grep "estimated duration" || true
