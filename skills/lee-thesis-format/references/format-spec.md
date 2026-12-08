# 李冠葦碩士論文格式規格

本規格來自對下列檔案的 OOXML 分析：

`/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/Inbox/姿斐論文/李冠葦-碩士論文（寫在論文之後）.docx`

分析日期：2026-06-10。

## 文件概況

- Word 檔案類型：Microsoft Word 2007+ `.docx`
- `docProps/app.xml`: Pages 169, Words 12895, Paragraphs 172, Lines 612
- `word/document.xml`: 780 個段落, 5 個表格, 5 個 drawing, 15 個手動分頁符號, 161 個 lastRenderedPageBreak
- 無 comments, 無 tracked insertions, 無 tracked deletions
- 主要 XML：`document.xml`, `styles.xml`, `numbering.xml`, `settings.xml`, `header*.xml`, `footer*.xml`

## 章節與大綱

Word UI 階層與 OOXML 的對應：

- 階層一 = `w:outlineLvl w:val="0"`
- 階層二 = `w:outlineLvl w:val="1"`
- 階層九 = `w:outlineLvl w:val="8"`

使用者指定的硬規則：

- `第x章` 設階層一。
- `第x節` 設階層二。
- 其餘段落全部設階層九。
- 目錄只呈現階層一與階層二。

已觀察到的章標題模式：

- 段落樣式多為 `af7`，顯示名稱是 `List Paragraph`。
- `w:numPr/w:ilvl=0`
- `w:outlineLvl=0`
- `w:jc=center`
- `w:spacing w:line=360`
- 文字本身不含 `第一章`，章編號由 Word numbering 產生。

已觀察到的節標題模式：

- 段落樣式多為 `af7`，顯示名稱是 `List Paragraph`。
- `w:numPr/w:ilvl=1`
- `w:outlineLvl=1`
- `w:jc=center`
- `w:spacing w:line=360`
- 文字本身不含 `第一節`，節編號由 Word numbering 產生。

內文與第三層以下：

- 正文多為 `w:outlineLvl=8`
- 第三層以下條列可有 `numPr`，但仍應為 `outlineLvl=8`
- 參考文獻條目與圖表說明也應為 `outlineLvl=8`，避免進入主目錄

## 多層次清單

主要清單定義在 `word/numbering.xml`。

核心層級：

- `ilvl 0`: `numFmt=taiwaneseCountingThousand`, `lvlText=第%1章`, `suff=nothing`
- `ilvl 1`: `numFmt=taiwaneseCountingThousand`, `lvlText=第%2節`, `suff=nothing`
- `ilvl 2`: `numFmt=ideographLegalTraditional`, `lvlText=%3、`, `suff=nothing`
- `ilvl 3`: `numFmt=taiwaneseCountingThousand`, `lvlText=%4、`, `suff=nothing`
- `ilvl 4`: `numFmt=taiwaneseCountingThousand`, `lvlText=（%5）`, `suff=nothing`
- `ilvl 5`: `numFmt=decimal`, `lvlText=%6.`, `suff=nothing`
- `ilvl 6`: `numFmt=decimal`, `lvlText=（%7）`, `suff=nothing`
- `ilvl 7`: `numFmt=lowerLetter`, `lvlText=%8.`, `suff=nothing`

已出現的章節清單重點：

- 主要章節多使用 `numId=1`，`abstractNumId=7`
- 第九章中的部分節標題曾出現 `numId=11`，但仍維持 `ilvl=1` 與 `outlineLvl=1`
- 判斷時優先看 `ilvl` 與 `outlineLvl`，再看 `numId` 是否需要統一

## 主目錄

主目錄應使用 Word TOC 欄位，不可手打。

規格：

- 欄位碼：`TOC \o "1-2" \h \z \u`
- 只收 `outlineLvl=0` 與 `outlineLvl=1`
- `toc 1` 用於章與前置項目
- `toc 2` 用於節
- 頁碼結果使用 `PAGEREF _Toc... \h`

原始檔曾出現 `TOC \o "1-3" \h \z \u`，後續修訂時必須依使用者規則改為 `1-2`。

`toc 1` 樣式重點：

- 字級約 10pt
- 有右定位點與點狀導引線，位置約 `9054` twips
- 常見章層級顯示為粗體

`toc 2` 樣式重點：

- 字級約 10pt
- 左縮排約 `240` twips
- 用於節層級

## 表目錄與圖目錄

表目錄與圖目錄是獨立欄位，不是主目錄的一部分。

表目錄：

- 欄位碼：`TOC \h \z \c "表"`
- 表標題使用 `SEQ 表 \* ARABIC`

圖目錄：

- 欄位碼：`TOC \h \z \c "圖"`
- 圖標題使用 `SEQ 圖 \* ARABIC`

已觀察到的 SEQ 欄位：

- `SEQ 圖 \* ARABIC`
- `SEQ 表 \* ARABIC`

注意：

- 圖表標題即使有 caption 樣式，也應維持階層九。
- 不要讓圖表標題因 `outlineLvl=0/1` 被抓進主目錄。

## 分節與頁碼

本文件至少有 14 個 section。每個 `w:sectPr` 屬於該 section 的結尾設定。

分節模式：

- Section 1: 封面起始區，無頁首頁尾引用
- Section 2: 題名與前置區，無正文頁碼
- Section 3: 中文摘要到表目錄附近，`pgNumType fmt=upperRoman`
- Section 4: 圖目錄區，`pgNumType fmt=upperRoman`
- Section 5: 第一章，`pgNumType start=1`
- Section 6: 第二章，延續正文頁碼
- Section 7: 第三章，延續正文頁碼
- Section 8: 第四章，延續正文頁碼
- Section 9: 第五章，延續正文頁碼
- Section 10: 第六章，延續正文頁碼
- Section 11: 第七章，延續正文頁碼
- Section 12: 第八章，延續正文頁碼
- Section 13: 第九章，延續正文頁碼
- Section 14: 參考文獻，延續正文頁碼

頁碼規則：

- 摘要、Abstract、謝誌、目錄、表目錄、圖目錄使用大寫羅馬頁碼。
- 第一章開始使用阿拉伯數字並從 1 開始。
- 後續章節只換頁首，不重設頁碼。
- footer 中使用 `PAGE` 欄位。

頁面設定：

- A4 直式，約 20.99 cm x 29.70 cm。
- 上邊界約 3.00 cm。
- 左、右、下邊界約 2.50 cm。
- 頁首約 1.50 cm。
- 頁尾約 1.75 cm。

## 頁首

章節頁首是以 section 切換的靜態文字。

已觀察到的頁首：

- `第一章  瘋狂世界`
- `第二章  我真的喜歡這份工作？`
- `第三章  在助人專業工作中，我發生了什麼事？`
- `第四章  我是誰？我被什麼事情卡住了？`
- `第五章  助人專業工作的照妖鏡`
- `第六章  助人專業工作中問題解決的底層邏輯`
- `第七章  原來已經在助人專業認同這條路上了！`
- `第八章  寫在助人專業認同之後-反思的原理`
- `第九章  幕後花絮`
- `參考文獻`

若新增或改章名，要同步檢查對應 section 的頁首。

## 字體與段落

常見字體：

- 中文：標楷體
- 英文與數字：Times New Roman
- 樣式 `Normal` 在 `styles.xml` 中是新細明體 12pt，但實際段落常用直接格式覆蓋，不能只看樣式

正文常見格式：

- 字級 14pt
- 左右對齊 `w:jc=both`
- 首行縮排兩字，常見 `firstLineChars=200` 與 `firstLine=560`
- 行距常見 `w:spacing w:line=360`
- 摘要區常見 `w:spacing w:line=500`, `lineRule=exact`

章節標題常見格式：

- 置中
- 粗體
- 14pt
- 由 Word 自動編號提供 `第x章` 或 `第x節`

## 驗證重點

交付任何論文 Word 前至少確認：

- 主 TOC 欄位是 `\o "1-2"`，不是 `\o "1-3"`。
- 所有章標題為 `outlineLvl=0` 並有 `ilvl=0`。
- 所有節標題為 `outlineLvl=1` 並有 `ilvl=1`。
- 其他非空正文段落不得使用 `outlineLvl=0` 或 `outlineLvl=1`。
- 第三層以下條列即使有 `numPr`，也要維持 `outlineLvl=8`。
- 前置頁維持羅馬頁碼，第一章從 1 開始。
- 章節頁首與實際章名一致。
- 圖表目錄由 `SEQ 表`、`SEQ 圖` 欄位產生。

