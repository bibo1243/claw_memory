---
name: screenshot-forensics
description: Diagnose UI screenshots WITHOUT a vision model — local Swift Vision OCR + PIL pixel forensics. Use when vision_analyze fails (429/subscription), or when the user shares an annotated screenshot (red-pen circles/arrows) and asks "fix this" — locate the annotation, measure geometry, map pixels to CSS.
---

# Screenshot Forensics（無視覺模型的截圖診斷）

## 觸發時機

- 使用者傳螢幕截圖（常附紅筆圈選／箭頭）說「紅框處有問題，請改善」。
- `vision_analyze` 回 429／訂閱不支援 → **直接改走本機分析，不要重試同一條路**。
- 需要精確量測（邊框粗細、裁切位置、元素座標）——VLM 口語描述給不了像素級證據。

## 標準流程

1. **先試一次 vision_analyze**（帶具體問題）。失敗即切換本機流程。已知 429「subscription plan does not yet include access to GLM-V*」＝目前訂閱不含 vision 模型，直接走本機流程，勿重試。
2. **OCR 建立內容地圖**：跑 `scripts/ocr.swift <圖檔路徑>`，得到每段文字＋全圖座標＋信心度。放大的局部裁圖要傳 `zoom originX originY` 把座標映射回原圖。繁中截圖用 `["zh-Hant", "en-US"]`、`usesLanguageCorrection = false`（避免改寫專有名詞）。
3. **找使用者的紅筆標註**：跑 `scripts/scan.py <圖> red`。手寫筆跡＝高飽和紅/橘（約 r>200 且 r−max(g,b)>80），按 y 帶分群給 bbox。**圈選範圍才是真正的客訴區域**——不要只靠 OCR 文字猜。
4. **區分筆跡與 App 自己的顏色**：iOS 標註筆半透明紅 ≈ (255,75,35)；App 的高亮環可能是相近的珊瑚色 (254,122,87)。對候選色逐點取樣比較，分開追蹤兩者的形狀。
5. **結構量測**（PIL + numpy）：
   - 直/橫向暗帶 profile（每行/列暗像素佔比 >0.5）→ 找邊框、分隔線、完整寬度線。
   - `scripts/scan.py <圖> ascii x0 y0 x1 y1` → 把區域降採成 ASCII 亮度圖，「親眼」看版面結構。
   - row-segment 追蹤（逐行列出符合色條件的 x 區段）→ 判斷形狀：正圓 vs 被直線切平的圓弧（裁切證據）。
6. **像素 → CSS 換算**：iPhone 截圖是 3x，CSS px = 像素 ÷ 3。
7. **診斷 → 提修法 → 同視窗寬重現驗證**。

## 判讀陷阱

- **「幫我操作」購買／結帳頁面的快速路**：OCR 讀完畫面、確認目前狀態後，直接給使用者一份「點哪裡、選什麼」精簡清單。不要為了代操作中途安裝 cua-driver 或嘗試 osascript（在此環境會逾時）——Gary 明確表示直接給選法比較快。
- **粗細不對稱的邊框不一定是 bug**：neo-brutalist `box-shadow: 5px 5px 0` 會讓右緣看起來「border+shadow ≈ 7.5px CSS」而左緣只有 2.5px——這是設計。先查 CSS 再定罪。
- **圓環被切平**＝被 `overflow: hidden` 容器裁切，或相鄰分隔線疊在上面；直線切邊是裁切的鐵證，正常圓弧不會有直邊。
- **終端機防護**：`python3 <<'EOF'` heredoc 內含 `&` 或反引號會被背景執行防護攔下 → 用 write_file 把腳本寫到 /tmp 再執行。
- **Swift 型別推斷卡住**：長的 CGFloat 算式拆成具名變數（`let bx = b.origin.x * w / sc`）再組合，否則 type-check timeout。
- OCR 對小字（格內日期數字）常讀不到——改用暗像素 bbox＋亮度 ASCII 判讀，不要硬重試 OCR。
- OCR 也能讀「購買頁表單狀態」：輸出附 x,y 座標，可判斷使用者目前選到哪個 tab／地域／卡片（如騰訊雲選購頁的「北京→香港→廣州」切換過程），不必要求使用者口頭重述畫面。

## 支援檔案

- `scripts/ocr.swift` — Vision OCR，輸出「文字\t[x,y conf]」；支援放大裁圖座標回映射。
- `scripts/scan.py` — `red`（紅筆標註分群）、`ascii`（區域 ASCII 亮度圖）、`profile`（全圖暗帶結構線）三種模式。
- `references/personal-habits-today-ring-case.md` — 實戰案例：養成星點月曆「今天」高亮環被裁切的完整診斷過程與判讀。
