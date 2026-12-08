---
name: macos-tts
description: Text-to-speech on macOS for Telegram delivery — preferred `edge-tts` neural voices for natural narration, fallback native `say`, plus audio conversion pitfalls (ffmpeg broken → afconvert).
metadata:
  {
    "openclaw":
      {
        "emoji": "🗣️",
        "os": ["darwin"],
        "requires": { "bins": ["say", "ffmpeg"] }
      }
  }
---

# macOS TTS（文字轉語音）

把文字變成語音檔交付（Telegram 用 MEDIA: 傳送）。三條路徑按優先序：

1. **Hermes 內建 `text_to_speech` 工具**（品質最好、最省事）。若報 `TTS configuration error (openai): Neither VOICE_TOOLS_OPENAI_KEY nor OPENAI_API_KEY is set`，代表使用者沒設 key——直接降級到路徑 2，不要重試。
2. **edge-tts 神經語音**（自然度遠勝系統聲音，使用者明確要求「更自然的聲音」時用這個）。
3. **macOS `say`**（完全離線的兜底）。

## 路徑 2：edge-tts（朗誦／敘事首選）

Binary 在 Hermes venv：`/Users/leegary/.hermes/hermes-agent/venv/bin/edge-tts`

```bash
# 列出中文聲音
/Users/leegary/.hermes/hermes-agent/venv/bin/edge-tts --list-voices | grep -E "zh-(CN|TW)"

# 從檔案合成（長文一次搞定；輸出直接是 mp3，Telegram 可用，免轉檔）
/Users/leegary/.hermes/hermes-agent/venv/bin/edge-tts \
  --voice zh-CN-XiaoxiaoNeural --rate=-8% --pitch=+2Hz \
  -f input.txt --write-media output.mp3
```

已驗證聲音：
- `zh-CN-XiaoxiaoNeural` 女聲、溫暖、適合散文朗誦（預設首選）
- `zh-CN-YunjianNeural` 男聲、渾厚；`zh-CN-YunxiNeural` 男聲、陽光
- `zh-TW-HsiaoChenNeural` 台灣女聲（腔調偏台）

實績：7.7 KB 文章單次合成約 10 分鐘 MP3 沒有問題；`--rate=-8%` 放慢語速適合說故事節奏。

## 路徑 3：say + afconvert

```bash
# 合成（Meijia 是台灣繁中聲音）
say -v Meijia -r 185 -o out.aiff -f input.txt

# 轉檔給 Telegram：用 afconvert，不要用 ffmpeg（見 Pitfalls）
afconvert -f m4af -d aac out.aiff out.m4a && rm out.aiff
```

## Pitfalls

- **ffmpeg 目前是壞的**（homebrew ffmpeg 8.x 載入時 `dyld: Symbol not found: _x265_api_get_215` 直接 Abort trap）。不要用它轉檔；改用 macOS 內建 `afconvert -f m4af -d aac in.aiff out.m4a`。修復方式是 `brew upgrade x265 ffmpeg`，但別指望它已修好。
- `afconvert` **不要加 `-b 96000` 位元率參數**，會報 `Error: Couldn't set audio converter property ('!dat')`；不帶參數直接轉就會成功。
- 長文先寫成 `.txt` 檔再用 `-f` 餵入，不要塞在命令列引數裡。
- 朗讀 Markdown／文件前先把內容整理成口語段落：去掉表格管線、標題符號、連結語法，表格改寫成敘述句，數字編號改成「第一、第二」，朗讀節奏才自然。
- 文件來源若是 .docx／.md，先用 `read_file` 抽文字（它會自動解開 docx），再進行上面的整理步驟。

## 交付格式

- Telegram：mp3 / m4a 都可以用 `MEDIA:/absolute/path` 傳送，會以音訊附件呈現。
- 長文章建議依章節拆 2～3 段分開交付，方便使用者分段收聽（每段檔名帶序號，如 `-01-guide`、`-02-prompt`）。
