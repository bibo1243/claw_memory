# 通用備援範本契約

## 權威範本

- Skill 內路徑：`assets/formal-meeting-agenda-template.docx`
- 版型來源：`115.01.21組織督導會議議程.docx`
- SHA-256：`9012c988cf9d060716f81116e46f150038306a5db3bbe8b329a2d330746385ec`
- 用途：只有在找不到同系列更新且已核定的議程時，作為正式會議通用備援底稿。
- 限制：原始內容來自組織督導會議，但固定 builder 會替換會議名稱、基本資料、追蹤列及全部報告議程；不得把原始人名、日期或議題帶入其他會議。

使用前重新計算 SHA-256。若不一致，不得使用固定 builder，先重新蒸餾範本。

## 版面

- 1 個 section。
- A4 直向：`11906 × 16838` twips。
- 邊界：上 `1440`、右 `1558`、下 `1440`、左 `1800` twips。
- 頁首頁尾距離：`851`、`992` twips。
- 保留標楷體、標題置中、既有段落行距與表格視覺。

## 編輯槽位

固定 builder 僅可在 SHA 相符時使用下列槽位：

| 槽位 | 原始位置 | 用途 |
|---|---|---|
| 機構名稱 | body paragraph 0 | 通常保留 |
| 文件名稱 | body paragraph 1 | 替換為本次正式會議名稱 |
| 時間至請假 | body paragraph 2–10 | 更新本次會議資料 |
| 追蹤標題 | body paragraph 11 | 保留 |
| 報告討論標題 | body paragraph 12–13 | 保留 |
| 追蹤表 | table 0 | 清除舊資料列後依本次項目重建 |
| 單位／對象 | 原 body paragraph 14 | 複製作為同層範本 |
| 議程項目 | 原 body paragraph 15 | 複製作為同層範本 |
| 臨時動議 | 原 body paragraph 28 | 保留並作為插入錨點 |

這些段落索引只適用於未變更的內附範本。使用者提供的新範本必須改用結構、樣式、bookmark、content control 或 OOXML 路徑等穩定定位器。

## 追蹤表

- 表格數：1。
- 樣式：`Table Grid`。
- 欄數：3。
- 標題：`單位｜項目/內容｜執行狀況`。
- 資料列數：依本次追蹤項目數動態建立。
- 不設定可能截斷文字的固定列高。
- 敘述欄允許多段落；短狀態欄維持簡短。

## 自動大綱

- `追蹤事項`、`報告及討論事項`、`臨時動議`：保留 `w:numPr`。
- 單位／對象段落：複製原單位段落完整 `pPr/numPr`。
- 議程項目段落：複製原項目段落完整 `pPr/numPr`。
- 不可只複製可見文字或手打編號。
- 不可把單位層與項目層顛倒。

## Package preservation

至少保留：

- `[Content_Types].xml`
- `_rels/.rels`
- `word/document.xml`
- `word/_rels/document.xml.rels`
- `word/styles.xml`
- `word/numbering.xml`
- `word/settings.xml`
- `word/theme/theme1.xml`
- `word/fontTable.xml`
- `word/footnotes.xml`
- `word/endnotes.xml`

除 `word/document.xml` 及必要的關聯外，不重建未要求變更的 package parts。

## Fidelity gates

- 範本檔保持原 SHA，不直接修改。
- 輸出仍為 A4 直向且只有 1 個 section，除非內容確實跨頁。
- 標題與會議基本資料外觀仍可辨識為原範本。
- 追蹤表維持三欄，無列序錯配或截斷。
- 報告及討論事項的單位與其子項層級正確。
- 全部頁面逐頁檢查；不能只看第一頁縮圖。
