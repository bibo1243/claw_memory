# QR／OCR 本機 fallback 操作細節（2026-08-22 實戰紀錄）

情境：vision_analyze 回 429（方案未含視覺模型）時的完整替代流程。

## 工具一次性安裝

```bash
brew install zbar --quiet        # /opt/homebrew/bin/zbarimg
# tesseract 已存在；語言包在 /opt/homebrew/share/tessdata（含 chi_tra/chi_sim）
```

## QR 解碼（優先、權威）

```bash
zbarimg -q --raw /path/card.jpg
# 成功範例輸出：
# https://www.instagram.com/ms.flower_life?igsh=MXY4M29sdGo3YTY0dA==&utm_source=qr
```

- 解出的 URL 直接寫入 `websites`，並與卡面文字（IG 帳號）交叉核對。
- `zbar_exit=4` = 圖中沒有 QR，是正常結果（例：店家卡背面只有 logo）。
- 灰階／放大後的圖（magick 輸出）也可再跑一次 zbar，但通常原圖成功率最高。

## 中文字 OCR（tesseract）

基準指令：

```bash
tesseract /path/card.jpg stdout -l chi_tra+eng --psm 3
```

難辨（藝術字、淺色印刷、手拿卡片微歪）時的增強組合：

```bash
# 裁切店名區後放大 + 灰階 + 對比拉伸 + 銳化
magick card.jpg -crop 960x400+0+200 +repage -colorspace Gray -resize 300% \
  -contrast-stretch 2%x2% crop.jpg
tesseract crop.jpg stdout -l chi_tra --psm 6   # 再試 7 / 8 / 11
```

### 驗證規則（實例：花若手作）

同一段店名跑了 4 組設定，`花若手作` 三次一致、`化右手作` 一次誤判 →
取多數決為「花若手作」，並在回覆中標注「OCR 三次確認」。
錯誤模式參考：手作→右手作、花→化（藝術字體左偏旁易吃掉）。

### 全圖無 QR 時

依版面分段裁切（上/中/下三條）各跑一次 tesseract + zbar，
確認背面確實只有英文標語（"All the good things our beautiful life…"）而無聯絡資訊。

## 與 save/update 流程接線

1. 第一張（正面）：QR URL → `websites`；卡面文字 → `rawText`；`save_card.py`。
2. 第二張（背面）：店名 → `name`/`organization` patch、標語 → `rawText` 併入；`update_card.py --id <id> --json <patch>`。
3. `card.jpg` 不重傳，保留含聯絡資訊那面。
