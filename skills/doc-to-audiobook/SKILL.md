---
name: doc-to-audiobook
description: 把文檔（docx/PDF/txt/md）朗讀成自然語音檔（MP3）。優先用 edge-tts 微軟神經網路聲音；內建 TTS 無 key、ffmpeg 損壞時的完整替代流程。使用者要求「唸給我聽」「生成音檔」「朗誦」文檔時使用。
---

# 文檔轉語音（Audiobook）

把任何文檔變成自然的朗讀音檔回給使用者。本機已驗證的完整流程。

## 觸發時機

- 使用者傳 docx / PDF / txt / md 並要求「唸給我聽」「朗讀」「生成音檔」
- 要求用「更自然的聲音」朗誦文字內容

## 快捷腳本

`scripts/tts.sh` 一行搞定（已驗證可跑）：

```bash
~/.hermes/skills/media/doc-to-audiobook/scripts/tts.sh 輸入.txt 輸出.mp3 [voice] [rate] [pitch]
# 預設：zh-CN-XiaoxiaoNeural -8% +2Hz；男聲例：... zh-CN-YunjianNeural
```

## 標準流程

1. **讀取文檔**：`read_file` 可直接抽取 `.docx`／`.ipynb`／PDF 文字（binary 自動 extracted_document）。長文用 offset/limit 分段讀完，確認沒截斷。
2. **整理文稿**：把全文寫成純文字檔（如 `~/.hermes/audio_cache/<標題>.txt`）。一般保留原文即可；表格與符號多的文件可輕度改寫成口語流。**不要自行刪減內容**。
3. **合成語音**（首選 edge-tts，直接輸出 MP3）：

```bash
/Users/leegary/.hermes/hermes-agent/venv/bin/edge-tts \
  --voice zh-CN-XiaoxiaoNeural --rate=-8% --pitch=+2Hz \
  -f ~/.hermes/audio_cache/input.txt \
  --write-media ~/.hermes/audio_cache/output.mp3
```

4. **驗證**：`afinfo output.mp3 | grep duration` 確認時長合理（約每分鐘 180–220 字）。
5. **交付**：回覆附 `MEDIA:/absolute/path/to/output.mp3`，並說明用的聲音與時長。

## 聲音目錄（已驗證可用）

| 語音 | 語言 | 特質 | 適用 |
|---|---|---|---|
| `zh-CN-XiaoxiaoNeural` | 中文(普通話)女 | 溫暖、Novel | **預設**：散文、故事、文章朗誦 |
| `zh-CN-YunjianNeural` | 男 | 渾厚 Passion | 男聲朗誦、旁白 |
| `zh-CN-YunxiNeural` | 男 | 陽光 Lively | 輕快內容 |
| `zh-TW-HsiaoChenNeural` | 台灣腔女 | Friendly | 台灣腔需求 |
| `zh-TW-YunJheNeural` | 台灣腔男 | Friendly | 台灣腔男聲 |
| `en-US-AriaNeural` | 英女 | General | 英文文檔 |

## 語速與音調

- 敘事/散文預設：`--rate=-8% --pitch=+2Hz`（放慢、微亮）
- 新聞/資訊類：不加參數（原速）
- 使用者趕時間：`--rate=+10%`
- 完整選項見 `edge-tts --help`

## 備援鏈（依序嘗試）

1. **edge-tts**（首選，最自然，免 key）
2. 內建 `text_to_speech` 工具——需 `VOICE_TOOLS_OPENAI_KEY`，**此機未設**，會直接報錯，不用先試
3. macOS `say`（聲音較機械）：`say -v Meijia -r 185 -o out.aiff -f in.txt` → `afconvert -f m4af -d aac out.aiff out.m4a`

## ⚠️ 本機坑（實測踩過）

- **ffmpeg 已損壞**：dyld `_x265_api_get_215` symbol 錯誤，任何呼叫都 Abort trap 6。不要用它轉檔。edge-tts 直接出 mp3 所以不需要它；`say` 流程用 `afconvert`。
- **afconvert 加 `-b 96000` 位元率旗標會報 `Couldn't set audio converter property ('!dat')`**——省略位元率參數直接 `-f m4af -d aac` 即可。
- edge-tts 路徑固定在 hermes venv：`/Users/leegary/.hermes/hermes-agent/venv/bin/edge-tts`（系統 python 沒裝）。
- 長文一律用 `-f 檔案` 輸入，不要塞命令列參數。
- 引號、驚嘆句（如「轰！轰！」）edge-tts 都能正常處理，不需改寫。

## 交付慣例

- 檔案放 `~/.hermes/audio_cache/`，檔名用有意義的拼音或英文＋序號。
- 回覆格式：簡述聲音選擇與總時長，然後 `MEDIA:` 路徑。多段長文可拆多個檔案分段交付。
- 主動提供替代選項一句話帶過（男聲/台灣腔/調速），不展開選單。
