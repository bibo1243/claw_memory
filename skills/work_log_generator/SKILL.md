---
name: Work Log Generator
description: 彙整 Gary 每日工作日誌。必須統合 Google 當日行事曆、LINE 當日工作對話、Gmail/e-mail 新收信件、Things 3 當日新增任務、Notion TaskDB、OneDrive/Inbox 當日新增與更新檔案、Get 筆記會議摘要等來源，產出符合機構格式的表格式 Word 工作日誌。採用三欄表格（項目、內容、進度／資料來源）搭配分類標題列，內含自動大綱編號、標楷體排版與可點擊附件連結。
---

# Work Log Generator（工作日誌產出器）

## 📌 用途

彙整 Gary 每日工作內容，經由多來源查核、Markdown 草稿或既有 Word 局部修訂，產出符合慈光基金會格式規範的 Word 工作日誌（.docx）。

每日工作日誌不是只看 Notion。除非使用者明確指定只處理單一檔案，否則應把下列來源作為統合參考：

0. **當日工作日誌收件匣**：凡使用者以 `@@` 標記，或明確說「預備放到今日工作日誌／預備記進今日工作日誌」的內容，先寫入 `Inbox/YYYY.MM.DD（星期）/工作日誌/YYYY-MM-DD_WorkLog_Inbox.md`；正式產生日誌時必讀並整併。
1. **Google 當日行事曆**：作為當天時間軸與正式行程基準，原行程名稱優先保留。
2. **LINE 當日工作對話**：作為實際工作流、主管交辦、活動協調、行政庶務與即時決策來源；需過濾私人閒聊、廣告與非工作訊息。即時抓取先載入 `line-today-work-summary` 與 `line-keyboard-walk-capture`，通過唯一入口 `line_keyboard_walk_copy.py preflight --count N` 後，只由 Hermes 內建 `computer_use` 依狀態機執行。不得執行舊腳本、`.command`、`.pyc` 或自行拼接快速鍵流程。
3. **Gmail / e-mail 新收信件**：作為履歷、發票、主管轉寄、外部通知與附件來源；只納入工作相關信件。
4. **Things 3 當日新增任務**：讀取 Gary 在該日新增到 Things 3 的任務，作為待辦、臨時交辦、個人提醒與工作主題補強來源。要看的是「該日加入的任務」，不是只看 Today / Inbox 現況。
5. **Notion TaskDB**：作為任務建立、更新、狀態與執行日期參考。
6. **檔案系統當日新增與更新檔案**：固定掃描 `OneDrive > 個人app > Inbox`、`OneDrive > 個人app` 全目錄、以及 macOS `下載資料夾`，作為附件、文件異動、下載資料、檔案摘要與查證來源。若發現有工作意義但原日誌沒有的檔案，需自動新增日誌項目或補到既有主題。
7. **Get 筆記會議摘要與錄音內容**：每日產生日誌時需到線上 Get 筆記（Get 筆記網頁／OpenAPI／MCP）查核當日是否有最新錄音、逐字稿或會議摘要，不可只靠本機舊檔、截圖或記憶判斷；若有，必須摘要到日誌中。摘要應放回對應的 Google Calendar 行程或實際工作主題下方，不另起機器化標題；若當日無 Get 筆記錄音內容，內部查核即可，不需硬放入日誌。**來源優先序**：只要同一主題同時有 Get 筆記與 Word 會議紀錄，先讀 Get 筆記掌握討論脈絡與重點，再用最新正式 Word 交叉校對已定案內容、附件名稱與用語；若兩者有衝突，以使用者最新修過的正式 Word 為準。

跨日延續項目需先比對前一日工作日誌。若昨天已完整記錄、今天沒有新的處理、決策、附件、回覆、狀態變動或待辦轉折，今日可不放入；若有變動，只列出今天新增或改變的部分，不重複昨天已寫過的背景與完整內容。

辨識工作相關 email 與 LINE 對話時，應參考震旦／人資系統員工基本資料，以及 Gary 指定的員工、主管、董事與重要 LINE 群組清單。見：
[`references/work_log_people_attention.md`](references/work_log_people_attention.md)

> 處理 Gary 的每日工作日誌、附件、PDF、Drive、寄信或「使用者已手動修 Word」情境時，先讀：
> [`references/gary_daily_work_log_protocol.md`](references/gary_daily_work_log_protocol.md)

> 特別注意：工作日誌寄信前必須取得 Gary 明確確認。若 Gary 已明說「可以寄出／同意寄出／寄出／準備寄出」，即可視為送信授權；若只是在修文、討論附件或詢問寄信方式，仍需先列出待寄資訊請 Gary 確認。
>
> 寄送工作日誌 email 時，預設 **只附正式 Word 附件**。信件內文嚴禁自行加入 Google Drive、OneDrive、SharePoint 或其他雲端連結，除非 Gary 明確要求在信裡附上連結。

---

## 🏗️ 文件格式規範（基於正式範本）

### 文件結構

```
┌────────────────────────────────────────────────────────────┐
│        財團法人台中市私立慈光社會福利慈善事業基金會           │  ← 機構名稱（16pt 粗體、置中）
│                        工作日誌                              │  ← 標題（16pt 粗體、置中）
│                                                            │
│  年度：115年　　　日期：115年03月06日    填表人：李冠葦       │  ← 資訊行（12pt、左對齊）
├────────────┬─────────────────────────────┬───────────────┤
│    項目    │            內容               │ 進度／資料來源 │  ← 表格標題列（灰底、粗體、置中）
├────────────┼─────────────────────────────┼───────────────┤
│ 🟦 行政組事務                                      │  ← 分類標題列（合併3欄、淺灰底 F2F2F2、14pt 粗體、置中）
├────────────┼─────────────────────────────┼───────────────┤
│ 任務名稱₋₂₀₂₆.₀₃.₁₉₍四₎│ 詳細內容說明...   │  待辦理/已完成 │  ← 資料列（日期後綴以下標呈現）
└────────────┴─────────────────────────────┴───────────────┘
```

### 字型與基本設定

| 項目         | 規格                |
| ------------ | ------------------- |
| 字型         | 標楷體（含東亞字元）  |
| 機構名稱/標題 | 16pt 粗體           |
| 資訊行       | 12pt                |
| 分類標題     | 14pt 粗體            |
| 表格標題列   | 12pt 粗體            |
| 內文         | 11pt                |
| 行距         | 1.15 倍（緊湊）      |
| 頁面邊距     | 上下左右 2.54cm      |

### 表格欄位設定

| 欄位 | 寬度 (cm) | 對齊方式 | 說明                                    |
| ---- | --------- | -------- | --------------------------------------- |
| 項目 | ≈4.0      | 左對齊   | 任務名稱 + 日期下標後綴                   |
| 內容 | ≈9.5      | 左對齊   | 詳細說明，含辦理情形、附件超連結等        |
| 進度／資料來源 | ≈2.5      | 置中     | 第一行狀態標註（如「待辦理」、「已完成」、「持續追蹤中」）；第二行標註本項資料來源 |

> ⚠️ **欄寬合計不可超過 A4 頁面可用寬度（約 16.5cm）**。
> 原設定 4.5+13.0+2.5=20cm 會超出版面，導致進度欄右側被裁切。

### 分類行（Category Row）

- **合併 3 欄**為一整行
- **粗體文字 + 淺灰背景**（Hex: F2F2F2）
- **14pt 字型 + 置中對齊**
- Gary 2026-05-24 更正：**占滿一整列的大分類只能使用下列固定名稱**，不可自行創造新類名；若內容不適合任何既有類別，才放入 `其他`：
  - `基金會總體業務`
  - `行政組業務`
  - `行政組-庶務股業務`
  - `行政組-文書股業務`
  - `行政組-資訊股業務`
  - `行政組-膳務股業務`
  - `財務業務`
  - `人資業務`
  - `社資業務`
  - `衛保業務`
  - `其他`
- 各固定大分類的預設歸屬：
  - `基金會總體業務`：慈光核心會議、組織發展會議、單位主管會議、會務會議、董事會議、跨單位會議、資深會議、資深督導會議、組織督導會議、專業顧問會議、與基金會財產有關的會議等全機構層級事務。
  - `行政組業務`：行政組會議與行政組整體事務。
  - `行政組-庶務股業務`：庶務股業務報告、股長工作週誌、庶務現場協調。
  - `行政組-文書股業務`：麗娟與文書股業務報告、正式文書處理。
  - `行政組-資訊股業務`：資訊股業務報告、系統與資訊維護。
  - `行政組-膳務股業務`：膳務股相關業務。
  - `財務業務`：會計、金流、帳務與財報相關事項。
  - `人資業務`：人事、假勤、考核、支持團體與員工制度相關事項。
  - `社資業務`：對外資源、捐助、社會資源協調。
  - `衛保業務`：衛教、感染管制、疾管、健康與稽查準備。
  - `其他`：以上皆不適合時使用。

### 項目切分規則

- 同一個大類別下，**一個主題就是一個項目**。
- 若內容屬於不同會議，**每一場會議必須自成一個獨立項目**，不可把不同會議內容混在同一項。例如：
  - `組織發展會議` 自成一項。
  - `慈光核心主管會議` 自成一項。
  - `資深會議／資深督導會議／董事會／單位主管會議` 亦各自獨立，不得與其他非該會議事項混寫。
- 會議項目應先歸到正確的大分類，再在該分類下各自成項；不可因為同一天都屬於「會議」就合併成同一項。
- 不可把多個並列主題塞進同一個項目標題，例如：
  - `慈光核心主管會議紀錄與財務稅務、員工旅遊方案整理`
  - 應拆成 `慈光核心主管會議紀錄`、`財務稅務`、`員工旅遊方案` 三個同層項目。
- 若原本是一場會議，但會後已可清楚分出幾個獨立工作主題，也應拆成多個項目；共同背景可留在各自內容首句簡短承接，不必硬綁成一個大標題。
- 項目標題若出現 `與`、`及`、`、` 等連接詞，需主動檢查是否其實包含多個主題；若是，就拆開。

### 項目欄日期後綴格式

- 每個任務項目標題若尾部帶有日期（如 `115.03.09` 或 `2026.03.09`），需自動拆分
- **日期部分以下標（subscript）呈現**，格式為：`-YYYY.MM.DD（星期）`
- 下標字型大小：**8pt**（比主文 12pt 明顯更小）
- 範例：`擬定加班制度` → 主文字 12pt + 下標 `-2026.03.09（一）` 8pt
- 此功能由 `_split_title_and_date()` 函數自動處理
- 注意：這個規則只適用於左欄「項目」標題尾端日期。**不可**把同樣的日期下標搬到內容欄每一則訊息句尾。

### 內容欄句尾小字規則

- Gary 2026-06-05 更正：**正式工作日誌預設不再輸出句尾來源小字**。
- 內容欄正文只寫工作內容與結論，不放 `〔資料來源：...〕`、`〔LINE〕`、`〔行事曆〕`、`〔某檔案.docx〕` 這類小字。
- 來源查核仍然必做，但改在對話回覆 Gary 時交代「本次查了哪些來源」。
- 若草稿中殘留 `〔資料來源：...〕`，正式 `.docx` 產生時也應自動剝除，不得留在成品中。
- LINE 來源若未抓到實際群組名稱，內部查核時可先記為 `LINE`；但正式日誌正文不要再顯示任何來源標示。
- Gary 2026-06-07 新規則：若 Gary 要求保留來源資訊，來源應放在右欄進度下方的小字區塊，維持可見但縮小為 8pt；不要改掛在左欄日期註解。

### 每個任務的「內容」欄結構（多層自動大綱編號）

內容欄支援 **Word 內建自動大綱編號**，六層架構：

```
一、  ← Level 0: taiwaneseCounting, 12pt, 粗體
  （一）  ← Level 1: taiwaneseCounting + 括號, 12pt
    1.  ← Level 2: decimal, 12pt
    （1）  ← Level 3: decimal + 括號, 12pt
      a.  ← Level 4: lowerLetter, 12pt
      (a)  ← Level 5: lowerLetter + 括號, 12pt
```

- Gary 2026-05-25 更正：內容欄正文不要再主動寫 `簡述：`。第一層條列應直接進入主題與內容，例如寫成「上午先協助收斂 6 月組織發展會議可行時段...」，不要先加一個空泛的 `簡述：` 標籤。

> ⚠️ **必須使用 Word 內建的自動大綱編號**（`apply_numbering_to_paragraph()`），不可手動打字編號。
> 當切換到新的上層時（例如新的「（一）」），需呼叫 `reset_outline_at_level()` 重設子層計數器。

使用範例：

```
一、整體概要
  （一）導入背景
    1. 完成需求訪談
    2. 確認預算方案
  （二）人員培訓
    1. 安排教育訓練            ← 1. 從頭開始（因為切換到新的（二））
      （1）具體步驟
        a. 第一小步
          (a) 子細節
附件：🔗 檔案名稱 (OneDrive)   ← 可點擊超連結
```

**注意**：此格式與參考範本一致，不使用「辦理情形」的行首格式。Gary 目前版本的正式 Word 預設只保留最後欄第一行的進度，不再輸出資料來源小字或右欄來源文字。

### 超連結處理

- **Word 文件中的附件連結必須是可點擊的超連結**（藍色、帶底線）
- 使用 `python-docx` 的 hyperlink XML 實作，不可僅存為純文字
- 連結目標預設為 OneDrive 的正式分享連結
- Gary 工作日誌附件自 2026-05-24 起預設採 **OneDrive 連結**；每日產出時必須把有工作意義的附件或主題資料夾補到對應段落，不可漏掉附件。
- 工作日誌附件一律以 **OneDrive / SharePoint 連結**為主，不使用 Google Drive 連結，除非 Gary 當次非常明確指定該文件不是一般工作日誌附件流程。
- 會議類工作日誌項目的附件呈現原則：正式 Word 只放兩個連結：`會議紀錄` 與 `會議所有附件資料夾`。附件資料夾內再放議程、錄音逐字稿、行事曆、圖片、簡報、表格與其他來源檔；日誌內不要逐一列出每個附件檔連結。
- OneDrive 連結預設分享權限為 **知道連結的人可檢視**；只有 Gary 明確要求可編輯時，才可改成可編輯連結。
- 若本日有來源附件、會議附件或雲端資料夾，產出後檢查 DOCX 的 `word/_rels/document.xml.rels`；若超連結數為 0，或預期附件沒有 `w:hyperlink`，視為未完成，必須補齊後才可交付。
- 正式 Word 預設不列「資料來源」文字，右欄標題使用「進度」並只填進度。來源查核結果改在對話回覆 Gary 時說明。
- 若 Gary 指定來源要保留，預設寫在右欄進度下方，使用 `資料來源：...`，字級統一 8pt；不得改掛在左欄日期註解。
- Markdown 純文字條列轉 Word 自動編號時，不可讓 `-` 留在編號後方；最終 Word 需檢查是否出現「一、-」「二、-」或段落開頭多餘 `-`。

---

## 📝 Markdown 草稿格式（中間產物）

### 用途

在產出最終 Word 前，先讓使用者閱讀確認內容。草稿檔使用 Markdown 格式撰寫。

### 命名慣例

```
{YYYY-MM-DD}_WorkLog_Draft.md
```

### 草稿結構

草稿中使用**縮排標記**來對應大綱層級：

```markdown
# 2026.03.06 工作日誌

## 行政組事務                    ← 分類標題（對應表格的分類行）
#### 任務標題名稱 115.03.06       ← 任務名稱（對應「項目」欄，尾部日期會變下標）
- **進度**：待辦理/已完成        ← 進度欄位
- L0: 整體工作概要               ← 大綱 Level 0 (一、)
  - L1: 導入背景                     ← 大綱 Level 1 (（一）)
    - L2: 完成需求訪談                ← 大綱 Level 2 (1.)
    - L2: 確認預算方案                ← 大綱 Level 2 (2.)
  - L1: 人員培訓                     ← 大綱 Level 1 (（二）)
    - L2: 安排教育訓練              ← 大綱 Level 2 (1.) ← 重新計數
      - L3: 具體步驟                  ← 大綱 Level 3 (（1）)
        - L4: 第一小步              ← 大綱 Level 4 (a.)
          - L5: 子細節            ← 大綱 Level 5 ((a))
- **附件**：[🔗 檔案名稱](https://tkcy3300-my.sharepoint.com/...)

## 其他                          ← 另一個分類
#### 另一個任務名稱
- **進度**：持續追蹤中
- L0: 說明內容...
```

### 層級對應

| Markdown 語法              | 對應表格元素           | 大綱編號    |
| -------------------------- | ---------------------- | ----------- |
| `## 分類名稱`              | 分類行（合併 3 欄灰底） | —          |
| `#### 任務標題 115.03.06`  | 項目欄 + 日期下標       | —          |
| `- **進度**：...`          | 進度／資料來源欄第一行   | —          |
| `- L0: 文字`              | 內容欄                 | 一、        |
| `  - L1: 文字`            | 內容欄                 | （一）      |
| `    - L2: 文字`          | 內容欄                 | 1.          |
| `      - L3: 文字`        | 內容欄                 | （1）        |
| `        - L4: 文字`      | 內容欄                 | a.          |
| `          - L5: 文字`    | 內容欄                 | (a)         |
| `- **附件**：[文字](URL)` | 內容欄附件行           | —          |

> 2026-06-05 更新：Gary 偏好正式 Word 完全不顯示來源，來源只在對話回覆交代；新日誌草稿也不要再寫 `- **資料來源**` 或句尾來源小字。
> 任何 `- 一般文字` 只表示 Markdown 草稿的條列，不是正文符號；轉成 Word 後必須變成自動編號後的純文字，不可殘留 `-`。
> 2026-05-08 更新：自動大綱不是只看畫面有「一、（一）」文字；產出前必須檢查 Word XML 內的內容欄正文段落都有 `w:numPr`。若缺少 `w:numPr`、或正文殘留 `- L0:` 到 `- L5:`，代表沒有真正套用 Word 內建自動大綱，必須修正後才可交付。
> 2026-05-08 更新：每次在對話中完成或更新工作日誌相關檔案，回覆 Gary 時都必須附本機可點連結；若雲端版本也已更新，需一併附上雲端連結。

---

## 🔄 完整作業流程（SOP）

### 步驟一：從 Notion 擷取任務

1. 使用 Notion MCP 的 `query-data-source` 查詢任務資料庫
2. 篩選條件：
   - 完成日期或更新日期落在目標日期
   - 狀態為「Done」或「In Progress」或相關狀態
3. 取得每筆任務的標題、狀態、描述等資訊
4. 若任務有細節頁面，進一步使用 `get-block-children` 取得頁面內容

### 步驟二：分類整理

1. 依任務性質分類到適當的類別（參考上方常見分類）
2. 確認每個任務的：
   - 說明（完整描述，不要空泛）
   - 進度（待辦理/已完成/持續追蹤中）
   - 資料來源（Google Calendar、LINE、Gmail、Notion、Get 筆記、Inbox、OneDrive、Downloads、震旦 HR 系統等；若多來源交叉驗證需一併列出）
   - 附件（找出本地對應檔案 → 比對 OneDrive 同步連結）

### 步驟三：產出 Markdown 草稿

1. 建立 `{YYYY-MM-DD}_WorkLog_Draft.md`
2. 按照上方草稿格式撰寫
3. **請使用者確認草稿內容**（這步必做）

### 步驟四：附件連結處理

1. 查找本地檔案路徑（通常在 `~/個人app/個人資料夾/` 下）
2. 對應 OneDrive / SharePoint 的雲端路徑，取得正式分享連結
3. 將連結嵌入 Markdown 草稿中

### 步驟五：產出 Word 文件

1. 執行 `scripts/gen_work_log_table.py` 腳本（見下方說明）
2. 輸入：Markdown 草稿路徑
3. 輸出：`{YYYY.MM.DD}_工作日誌.docx` → 存放至 `~/個人app/個人資料夾/工作日誌/`
4. 產出後不可只用 `textutil` 或畫面預覽判斷格式；若本輪有處理日期下標、來源下標、自動大綱或附件超連結，需直接檢查 DOCX 內部 XML：
   - 日期欄需為 `日期：115年MM月DD日（星期）`
   - 項目日期後綴需帶下標
   - 內容欄不得留下 `〔資料來源：...〕` 這類句尾來源小字。
   - 附件需保留 `w:hyperlink`

### 特殊呈現規則

- 若 Gary 指定「上午休／上午特休／下午休／請假」不要寫在內容裡，而要另外呈現，應新增一筆**獨立項目列**，不可塞回其他工作內容首句。
- Gary 2026-05-19 更正：若為「上午休／上午特休」這類半天請假，預設不是一般資料列，而是**整列合併三欄**的獨立提示列，位置通常放在表頭後、正式分類前。
  - 呈現方式比照分類列：整列合併三欄、置中。
  - 列內只放簡短文字，例如：`上午特休`。
  - 不在該列放進度、內容句子、日期下標或資料來源下標。
  - 不可再寫成一般任務列，例如「上午特休半日-YYYY.MM.DD（星期）／今日上午特休半日。」。
- 日期欄一律帶星期幾，例如：`115年05月18日（一）`，不可漏掉括號星期。

### 步驟六：補充冠葦大腦（必做收尾）

1. 每次完成正式 Word 工作日誌，或依 Gary 指示修訂既有工作日誌後，必須立即使用 `guanwei-brain` 技能更新索引。
2. 更新時一律以「最新正式 Word」為準，不讀 `backup`、`備份` 或中間草稿檔。
3. 若同次處理昨天、今天、未來或多日工作日誌，需把所有本次新增／修訂的正式 Word 一併匯入，避免跨日決策與待追蹤事項漏接。

### 寄信附件規則

- 工作日誌寄信時，預設只附 **最新正式版 Word 檔**。
- 不得在信件正文自行補上 Google Drive / OneDrive / SharePoint 連結。
- 不得以「方便查看」為理由額外加上任何雲端網址。
- 只有 Gary 明確要求「信內也附雲端連結」時，才可加入。
- 寄出前必須再次確認附件就是當下最新正式版，而不是先前寄送過的舊版或規則剛改但尚未同步到 Word 的版本。
- 若正式 Word 內含附件雲端連結，寄出前必須確認其平台預設為 **OneDrive**，且分享權限至少為 **知道連結的人可檢視**；若 Gary 明確要求可編輯，再改為可編輯。
4. 更新完成後，至少做一次關鍵字查詢或檢查 `references/index.md` / `references/active-followups.md`，確認新日誌中的重要決策、待追蹤事項與跨日脈絡已進入冠葦大腦。
5. 回覆 Gary 時需簡短說明：「工作日誌已完成，冠葦大腦也已同步補充。」若因檔案鎖定、Word 未同步或腳本錯誤而無法更新，必須明確告知。
6. 回覆 Gary 時，必須附上本輪完成或更新的正式工作日誌檔案連結，至少包含本機 Word；若 Markdown 也有同步更新，可一併附上。若 SharePoint / OneDrive 已成功更新，也提供雲端連結；若因鎖定未能覆蓋，需明確說明雲端仍是舊版。

常用指令範例：

```bash
/usr/bin/python3 /Users/leegary/.agents/skills/guanwei-brain/scripts/ingest_work_logs.py \
  "/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/個人資料夾/工作日誌/2026.05.01（五）工作日誌-冠葦.docx"
```

---

## 🛠️ 技術實作要點

### 使用 python-docx

```bash
pip3 install python-docx
```

### 表格建立核心邏輯

```python
from docx import Document
from docx.shared import Pt, Cm, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import OxmlElement, parse_xml

# 初始化大綱編號引擎（必須在建表前）
init_outline_numbering(doc)

# 建立表格（3 欄）
table = doc.add_table(rows=1, cols=3, style='Table Grid')

# 設定欄寬（合計不可超過 16.5cm）
widths = [Cm(4.0), Cm(9.5), Cm(2.5)]
for i, width in enumerate(widths):
    table.columns[i].width = width
```

### 分類行（跨欄合併）的實作

> ⚠️ **python-docx 合併儲存格的常見陷阱**
>
> `table.add_row()` 會建立 N 個 `<w:tc>` 元素。**只設 `gridSpan` 不會自動移除多餘的 `<w:tc>`**，
> 必須手動 `tr.remove(tc)` 才能真正合併。否則 Word 會把多餘的 `<w:tc>` 當作額外格子渲染，
> 導致分類標題列看起來格式異常（雖然第一格有 gridSpan=3，但後面還有 2 個空白格子）。
>
> **正確四步驟**：
> 1. `table.add_row()` → 此時有 N 個 `<w:tc>`
> 2. `tr.remove(tc)` → 移除多餘的 `<w:tc>`，只保留第 1 個
> 3. 設定 `gridSpan = N` → 在保留的 `<w:tc>` 上宣告佔幾欄
> 4. 設定格式與內容 → 對唯一的 cell 設定文字、字型、底色

```python
def add_category_row(table, category_name):
    """新增分類標題行（合併3欄、淺灰底、置中、14pt粗體）"""
    row = table.add_row()

    # 🔑 關鍵：從 XML 層級移除多餘的 <w:tc>，只保留第一個
    tr = row._tr
    tcs = tr.findall(qn('w:tc'))
    for tc in tcs[1:]:       # 移除第 2、3 個 <w:tc>
        tr.remove(tc)

    # 設定 gridSpan 合併三欄
    cell = row.cells[0]
    tcPr = cell._tc.get_or_add_tcPr()
    gridSpan = OxmlElement('w:gridSpan')
    gridSpan.set(qn('w:val'), '3')
    tcPr.append(gridSpan)

    # 設定文字
    cell.text = category_name

    # 設定淺灰底色
    shading_elm = OxmlElement('w:shd')
    shading_elm.set(qn('w:fill'), 'F2F2F2')
    cell._tc.get_or_add_tcPr().append(shading_elm)

    # 設定文字格式
    for para in cell.paragraphs:
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in para.runs:
            run.font.name = '標楷體'
            run._element.rPr.rFonts.set(qn('w:eastAsia'), '標楷體')
            run.font.size = Pt(14)
            run.bold = True
```

### 表格標題列格式（灰底 D9D9D9）

```python
# 表格標題列
hdr_cells = table.rows[0].cells
for cell in hdr_cells:
    # 設定灰底
    shading_elm = OxmlElement('w:shd')
    shading_elm.set(qn('w:fill'), 'D9D9D9')
    cell._tc.get_or_add_tcPr().append(shading_elm)
    
    # 設定置中粗體
    for para in cell.paragraphs:
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in para.runs:
            run.font.name = '標楷體'
            run.font.size = Pt(12)
            run.bold = True
```

### 超連結實作（可點擊）

```python
def add_hyperlink(paragraph, text, url):
    """新增可點擊的超連結"""
    part = paragraph.part
    r_id = part.relate_to(
        url,
        docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK,
        is_external=True
    )
    
    hyperlink = OxmlElement('w:hyperlink')
    hyperlink.set(qn('r:id'), r_id)
    
    new_run = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    
    # 設定藍色+底線
    color = OxmlElement('w:color')
    color.set(qn('w:val'), '0563C1')
    rPr.append(color)
    
    u = OxmlElement('w:u')
    u.set(qn('w:val'), 'single')
    rPr.append(u)
    
    new_run.append(rPr)
    new_run.text = text
    hyperlink.append(new_run)
    
    paragraph._p.append(hyperlink)
    return hyperlink
```

### 內容欄套用大綱編號

```python
# 在內容欄的段落中套用自動編號
cell = row.cells[1]

p1 = cell.paragraphs[0]
add_run_to_paragraph(p1, '系統導入相關')
apply_numbering_to_paragraph(p1, 0)  # 一、

p2 = cell.add_paragraph()
add_run_to_paragraph(p2, '導入背景')
apply_numbering_to_paragraph(p2, 1)  # （一）

p3 = cell.add_paragraph()
add_run_to_paragraph(p3, '完成需求訪談')
apply_numbering_to_paragraph(p3, 2)  # 1.

# 切換到新的（二）時，重設 1. 的計數器
reset_outline_at_level(2)
p4 = cell.add_paragraph()
add_run_to_paragraph(p4, '人員培訓')
apply_numbering_to_paragraph(p4, 1)  # （二）
```

### 踩坑記錄

| 問題 | 原因 | 解法 |
|------|------|------|
| 編號後出現大段 Tab 空白 | Word 預設後置字元為 Tab | 加入 `<w:suff w:val="nothing"/>` |
| 每個（一）下的 1. 不從頭開始 | 同一 numId 的計數器會持續累加 | 使用 `lvlOverride` + `startOverride` |
| 分類列合併異常 | 只設 gridSpan 未移除多餘 tc | `tr.remove(tc)` 移除多餘元素 |
| 欄寬超過 A4 頁面 | 4.5+13+2.5=20cm 超過 16.5cm | 改用 4.0+9.5+2.5=16cm |
| 字型未套用到東亞字元 | python-docx 的 font.name 只設 ASCII | 額外設定 rFonts.eastAsia |
| Word 內出現 `- L1:` / `- L2:` | Markdown 大綱標記未被產生器解析，直接寫入正文 | `gen_work_log_table.py` 必須先解析 `^-\s*L([0-5]):`，套用 `apply_numbering_to_paragraph()` 後只寫入標記後文字；既有 Word 已被使用者手修時，不可重產覆蓋，應直接局部移除標記並同步回 Markdown |
| 畫面看似有編號但不是自動大綱 | 只用文字或手修段落補上「一、（一）」而未套 `numPr` | 產出前執行內容欄 XML 檢查；所有非附件正文段落都必須有 `w:numPr`，否則停止輸出並修正 |
