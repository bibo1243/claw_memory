---
name: Lee Thesis Format
description: 修訂、續寫、重整或檢查李冠葦碩士論文 Word 檔時必用。重點包含 Word 分節、頁碼、頁首、真正自動目錄、Word 大綱階層、章節自動編號、表目錄、圖目錄與論文格式一致性。
---

# Lee Thesis Format

## 最高規則

本 skill 適用於李冠葦碩士論文格式，特別是：

- `/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/Inbox/姿斐論文/李冠葦-碩士論文（寫在論文之後）.docx`
- 同一篇論文的後續版本、送審版、口試版、定稿版
- 需要延續此 Word 格式的相關論文檔案

工作前先備份原檔，不可直接覆蓋使用者手修的最新版。格式判斷以 `.docx` 內部 OOXML 為準，不只看 Word 畫面或抽出的純文字。

## 大綱階層硬規則

這是本論文自動目錄與章節格式的核心，不可改掉：

- `第x章` 設為 Word 階層一，OOXML 是 `w:outlineLvl w:val="0"`。
- `第x節` 設為 Word 階層二，OOXML 是 `w:outlineLvl w:val="1"`。
- 其餘段落、正文、引文、條列、參考文獻條目、圖表說明，全部設為 Word 階層九，OOXML 是 `w:outlineLvl w:val="8"`。
- 主目錄只呈現階層一與階層二，TOC 欄位必須使用 `TOC \o "1-2" \h \z \u`。
- 不可讓階層三以下或一般正文進入主目錄。

## 自動章節編號

章、節要使用 Word 多層次清單或 OOXML `w:numPr`，不可手打 `第一章`、`第一節` 冒充編號。

標準對應：

- 章標題：`List Paragraph` 類型段落，`w:numPr/w:ilvl=0`，`w:outlineLvl=0`，編號文字由 `numbering.xml` 產生為 `第%1章`。
- 節標題：`List Paragraph` 類型段落，`w:numPr/w:ilvl=1`，`w:outlineLvl=1`，編號文字由 `numbering.xml` 產生為 `第%2節`。
- 標題段落文字本身只放標題內容，不要把 `第一章`、`第一節` 手打進段落文字。
- 若 Word 產生多個 `numId`，優先確認 `ilvl`、`outlineLvl` 與目錄結果正確；能維持同一組多層次清單時則維持同一組。

已分析到的多層次清單主要格式：

- `ilvl 0`: `第%1章`
- `ilvl 1`: `第%2節`
- `ilvl 2`: `%3、`
- `ilvl 3`: `%4、`
- `ilvl 4`: `（%5）`
- `ilvl 5`: `%6.`
- `ilvl 6`: `（%7）`
- `ilvl 7`: `%8.`

第三層以下可作為內文條列或細目，但必須保留 `outlineLvl=8`，不要進主目錄。

## 目錄規則

主目錄必須是 Word 自動目錄，不是手打文字。

檢查重點：

- 主 TOC 欄位碼使用 `TOC \o "1-2" \h \z \u`。
- 目錄項目由 Word 依 `outlineLvl 0` 與 `outlineLvl 1` 產生。
- `toc 1` 呈現章層級，`toc 2` 呈現節層級。
- 頁碼以 `PAGEREF _Toc... \h` 類欄位顯示，`_Toc...` bookmark 由 Word 自動管理，不要手動偽造。
- 目錄更新後要重新檢查是否只含章與節。

表目錄與圖目錄分開處理：

- 表目錄使用 `TOC \h \z \c "表"`。
- 圖目錄使用 `TOC \h \z \c "圖"`。
- 圖表標題應使用 `SEQ 表 \* ARABIC` 或 `SEQ 圖 \* ARABIC` 欄位，並維持階層九，避免進入主目錄。

## 分節與頁碼

這份論文用多個 section 管理頁碼與頁首。不可把所有分節合併成單一 section。

基本模式：

- 封面與前置頁不顯示正文頁碼。
- 摘要、Abstract、謝誌、目錄、表目錄、圖目錄使用大寫羅馬頁碼，OOXML 是 `w:pgNumType w:fmt="upperRoman"`。
- 第一章開始重新起算正文頁碼，OOXML 是 `w:pgNumType w:start="1"`，之後各章分節延續阿拉伯數字頁碼。
- 各章使用不同 section 以切換頁首文字，例如 `第一章  瘋狂世界`、`第二章  我真的喜歡這份工作？`。
- `w:sectPr` 在 OOXML 中屬於前一節的結尾設定；分析時不要把它誤判成下一節設定。

標準頁面設定：

- A4 直式，約 21.0 cm x 29.7 cm。
- 上邊界約 3.0 cm。
- 左、右、下邊界約 2.5 cm。
- 頁首約 1.5 cm。
- 頁尾約 1.75 cm。

## 字體與段落

實際格式要看段落直接格式，不能只看樣式名稱。這份論文許多段落使用直接格式覆蓋 Word 樣式。

常用格式：

- 中文主要字體：標楷體。
- 英文與數字主要字體：Times New Roman。
- 正文常用 14pt。
- 正文常用首行縮排兩字，OOXML 常見 `firstLineChars=200` 與 `firstLine=560`。
- 正文常用左右對齊，OOXML 是 `w:jc w:val="both"`。
- 正文行距常見 `w:spacing w:line="360"` 或摘要區 `w:line="500"`。
- 章、節標題置中、粗體、14pt，編號由 Word 自動產生。

## 修訂流程

每次修改論文 Word 前：

1. 找到使用者指定或目前最新的 `.docx`，以該檔為唯一基礎。
2. 先複製備份，備份檔名加上時間戳。
3. 先執行本 skill 的檢查腳本，掌握原本 section、TOC、outline、numPr 狀態。
4. 修改內容時，同步維持章節 `numPr`、`outlineLvl`、分節、頁首、頁尾與頁碼設定。
5. 若新增章節，新增對應 section 與頁首；正文頁碼延續，只有第一章可 `start=1`。
6. 修改目錄後，讓 Word 更新欄位，或至少設定 `w:updateFields` 並提醒使用者開啟 Word 後更新目錄。
7. 完成後重新跑檢查腳本，確認主目錄只抓階層一與階層二。

若是在 headless 環境中處理 DOCX，Microsoft Word 無法穩定開啟更新目錄時：

- 先用 `apply_lee_thesis_format.py` 產生帶有正確 outline、numbering、section、header/footer、TOC 欄位的 DOCX。
- 先用 LibreOffice 匯出 PDF，作為目前版面頁碼的證據。
- 再用 `refresh_visible_toc_from_pdf.py` 依 PDF 頁碼回填主目錄可見列；此腳本會保留 `TOC \o "1-2" \h \z \u` 自動欄位，並用直接格式產生穩定可讀的目錄列。
- 因可見目錄列在 headless 模式下是穩定 fallback，腳本會移除 `w:updateFields` 開檔自動更新旗標，避免 Word 開檔時在空 TOC 欄位中自動生成第二份目錄。
- 因目標檔可能沒有原論文相同的 numeric style ID，不要依賴 `styleId="11"`、`styleId="2"` 作為 TOC 樣式；可見目錄列用直接格式設定字體、縮排、右定位點與點狀導引線。
- 表目錄與圖目錄若沒有 `SEQ 表` / `SEQ 圖` 欄位，保持空的自動欄位，不手打不存在的圖表項目。
- 表目錄與圖目錄標題需各自新頁，必要時對標題加 `pageBreakBefore`。
- Microsoft Word 比 LibreOffice 更嚴格，所有 `w:pPr` 子節點必須依 WordprocessingML schema 排序；修改腳本輸出前要執行 `normalize_ppr_order()`，否則 Word 可能跳出「找到無法讀取的內容」。
- 同理，`w:rPr` 與 `numbering.xml` 的 `w:lvl` 子節點也必須依 schema 排序；若 Word 修復視窗顯示「清單 1」，優先檢查 `w:lvl` 順序，標準順序至少要維持 `start -> numFmt -> lvlRestart -> suff -> lvlText -> pPr -> rPr`。
- 不要清掉封面與題名頁既有 section；姿斐論文這類模板需保留前 22 段內的原始 section，之後才重建摘要、目錄、正文與參考文獻分節。
- 正文分節要掛在「下一章標題的前一段」，不可掛在章標題段落本身，否則章標題可能落入上一個 section，造成第一章仍顯示羅馬頁碼。
- 若表目錄、圖目錄因回填後才被強制新頁，需用最終 PDF 再跑一次 `refresh_visible_toc_from_pdf.py`，讓主目錄中的表目錄、圖目錄頁碼更新成最終頁碼。

## 檢查工具

使用 bundled script 檢查：

```bash
python3 ~/.codex/skills/lee-thesis-format/scripts/inspect_docx_format.py "/path/to/thesis.docx"
```

套用格式：

```bash
python3 ~/.codex/skills/lee-thesis-format/scripts/apply_lee_thesis_format.py "/path/to/input.docx" "/path/to/李冠葦-碩士論文（寫在論文之後）.docx" "/path/to/output.docx"
```

回填 headless 目錄可見結果：

```bash
python3 ~/.codex/skills/lee-thesis-format/scripts/refresh_visible_toc_from_pdf.py "/path/to/output.docx" "/path/to/rendered.pdf" "/path/to/output.docx"
```

若需要完整格式細節，讀取：

- `references/format-spec.md`
