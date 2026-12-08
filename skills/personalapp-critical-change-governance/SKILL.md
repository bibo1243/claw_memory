---
name: PersonalApp Critical Change Governance
description: 當任務涉及 `/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app`、OneDrive 同步資料、`repair-website`、Firebase Hosting/Database、磁碟清理、資料救援、版本回切、登入綁定、權限修補時必用。要求先鎖定權威來源、先唯讀診斷、先建立可回復點、先在 preview 驗證，再進行實際變更。
---

# PersonalApp Critical Change Governance

## 何時必用

只要命中以下任一條件，就必須先套用本 skill：

- 使用者提到 `個人app`
- 任務路徑在 OneDrive 同步目錄內
- 任務涉及 `repair-website`
- 任務涉及 Firebase Hosting、Firestore、Realtime Database
- 任務包含刪除、清理、回切、還原、救援、deploy、rollback
- 任務包含登入、綁定、授權、管理後台、權限控制

## 不可違反的硬規則

1. `個人app`、OneDrive 快取、Firebase live、正式資料庫都視為高風險區。
2. 在 restore 任務中，不可先重寫，再找原版；必須先找權威來源。
3. `localStorage`、`sessionStorage`、URL query、handoff cache 不能當最終授權依據。
4. 沒有快照、preview、備份或等效回復點，不可做刪除、回切、deploy。
5. 使用者若說 `先別動`、`先找原因`、`不能亂動`，一律先唯讀診斷。
6. 未經使用者同意，不可順手改與主問題無關的頁面或流程。

## 權威來源排序

### 檔案/資料恢復

1. OneDrive / 系統可還原來源
2. 備份
3. Firebase / Hosted 歷史版本
4. Git 歷史
5. 本地現存檔
6. 截圖、對話、記憶

### 網站/前端恢復

1. Firebase Hosting 歷史版本
2. Preview channel 驗證
3. Git 對應版本
4. 本地工作樹
5. 截圖與對話線索

## 強制工作流程

### 1. 先分類風險

- `R0` 純查詢
- `R1` 一般本地修改
- `R2` 權限/登入/同步邏輯
- `R3` 刪除/清理/回切/live deploy/database

`R2`、`R3` 一律當高風險任務處理。

### 2. 先做唯讀診斷

先回答以下問題，未回答前不要改：

- 權威來源是什麼
- 爆炸半徑在哪裡
- 當前 live / local / preview / backup 各自代表什麼
- 是否已有可回復點

### 3. 再決定恢復或修補路徑

- 若使用者要的是舊版還原，先找版本，不先重寫
- 若使用者要的是權限修補，先畫資料流，不先局部補丁
- 若使用者要的是清理空間，先排除禁區，再列白名單

### 4. 高風險操作前必做

- 建立備份、preview channel、或等效回復點
- 列出要動的精確路徑/版本/站台
- 說明驗證矩陣

## 隔離可驗收版本：先完成端到端，再擴充矩陣

使用者要求「實際製作／真實測試／提供測試入口」且禁止正式上線或正式資料寫入時，交付物必須是可操作的隔離版本，不是只有核心函式與單元測試。

1. **先鎖定來源與禁區。** 唯讀確認現役 service 的 public root、symlink 的實際 release、前端 adapter 的真正資料來源及 AGENTS 規則；保存必要原碼與 hash。資料夾名、Hosting 名稱或舊 SDK 名稱不是現役來源證據。不得為測成功路徑呼叫正式 mutation、deploy、重啟服務或變更路由。
2. **先交付最小垂直切片。** TDD 順序採「一個核心行為 RED/GREEN → 畫面接線 → 瀏覽器操作 → 真實下載或回讀」，儘早完成至少一條可操作的搜尋→匯出／備份→還原路徑，再增加邊界測試。不可把工具預算耗在一串核心 RED/GREEN，直到最後才建 HTML。不要順手增加不在需求內的維護模式等功能。
3. **隔離本身要有證據。** 預設全新本機目錄、合成資料、獨立 storage namespace、loopback server，且不載入正式 SDK／憑證。用 CSP 和瀏覽器網路紀錄核對沒有外部資料請求。副本 localStorage 實作只證明隔離副本，不代表正式 DB restore／transaction 已驗證；不能將 demo role switch 當成真實授權。
4. **入口必須驗證實際內容。** HTTP 200、目錄索引、伺服器啟動或 browser launch 成功都不等於可驗收。必須開啟指定 URL，核對預期畫面，操作按鈕並保存實際下載檔、畫面或回讀與測試輸出。交付時說明 loopback 僅限該機器、服務生命週期及重啟命令。
5. **保留最後驗收預算。** 必備 UI／瀏覽器路徑先於額外功能；結尾預留原碼前後 hash、可重跑命令、README、檔案清單及已完成／未完成矩陣。未跑完 browser GREEN 就明說未完成，不得以核心 exit=0 抵充全部驗收。
6. **測試證據要能證明正確原因。** 每輪檢查 exit code 與原始錯誤，語法／import 錯誤不是有效功能 RED。若實作早於有效 RED，誠實標記流程缺口，不用暫時隱藏 export 後重跑去冒充原本 test-first 的證據。最終以未臨時禁用功能的完整版本重跑。

篩選匯出／備份還原驗收清單與隔離副本的限制：`references/isolated-acceptance-delivery.md`。

### 隔離版依現役 schema 升級

使用者要求「先核對現役 schema，再最小實作與真實測試」時，按此順序執行，不以舊 demo 的幾個欄位代替現行業務模型：

1. **唯讀核對再改動。** 確認現役 release／symlink，將現役原碼 hash 與本機來源對比；閱讀欄位定義、實際保存 payload、讀取 adapter 及跨集合投影。原碼只能證明模型，不代表已核實正式資料內容。修改前備份來源、tests、可操作舊交付包與 hash manifest。
2. **先做欄位對映。** 區分保存欄位、衍生業務欄位、UI 控制與技術／敏感欄位，逐欄標註來源、缺值與型別語意。分類、標籤、通路分派、reserved 不是同一概念；未涵蓋的業務欄位須明列缺口，不可列出缺口後仍稱「全欄位完成」。舊版相容欄位不可冒充現役 schema。
3. **共用欄位 registry。** 勾選、文字／選單、數值／日期範圍、表格及 CSV 共用定義與資料投影。空白不限、跨欄 AND；取消勾選清空該欄全部條件；選項從完整隔離資料去重，還原後重新產生，不受其他篩選截斷。區間包含邊界，缺值不臆測為零，日期明示時區／截日語意。
4. **先驗收一條業務路徑。** 用可區分分類與通路的合成資料，僅選一通路，核對跨分頁下載的完整集合及全部 CSV 欄位；再驗證多條件、清除、零筆與還原後選項更新。零筆明確提示，不退回全部；若契約是不下載空白 CSV，必須實測無下載事件。
5. **測真正交付包。** 核心與頁面回歸外，解壓最終 ZIP，對其 HTML 再跑欄位、選單及真實下載驗收；新版 fixture 使用獨立 storage namespace。保存網路與 page errors 證據。舊固定欄數契約需替換時，說明理由並保留原測試／備份，不能略過安全回歸。
6. **避免選單事件覆寫。** 原生選單可能先 `input` 再 `change`；若前者先 render 並把舊文字值同步回選單，後者會讀到被清空的值。文字輸入與建議選單分開處理，先提交選值再 render；用真實瀏覽器 `select_option` 驗證，不能只測 option 存在。

欄位對映、事件順序陷阱與驗收範例：`references/schema-driven-isolated-upgrades.md`。

## 訂單編號改造規則

當需求是縮短訂單編號或改變訂單顯示格式時，優先採用「內部文件 ID 與公開編號分離」，不要直接把既有 `orderId` 文件 ID 改成日期序號：

1. 保留既有文件 ID、冪等 request ID、取消/留言/庫存異動引用；新訂單另加 `orderNumber` 欄位。
2. 公開格式由明確時區的日曆日加三位序號組成，例如 `YYYYMMDD-001`；不要用伺服器 UTC 或瀏覽器日期猜測使用者所在日。
3. 每日序號必須以「每日 counter 文件 + Firestore transaction」原子遞增，且序號更新與訂單建立在同一交易中；交易重試不可重複編號。
4. 先檢查同一 `requestId` 的既有訂單，再分配新序號；重送必須回傳原 `orderNumber`，不能再消耗序號。
5. 舊訂單沒有 `orderNumber` 時，所有顧客端、管理端、列印與查詢畫面都要 fallback 到原文件 ID，禁止批次重編既有訂單。
6. 驗證至少包含：時區跨日單元測試、同 request 重送、不同顧客並行下單、庫存不足時 counter/order 一起回滾、顧客端與管理端顯示、舊訂單相容性。
7. 若專案測試腳本會忽略額外參數而執行全套測試，改用直接的 targeted test command；同時分辨本次新增失敗與既有 baseline 失敗，不得把未跑完的測試宣稱為通過。

詳細欄位與驗證範例見 `references/order-number-migration.md`。

## 權限與登入矩陣

任何 auth / binding / permissions 變更，至少驗證：

- 已綁定者首次登入
- 已綁定者二次登入
- 已解綁者
- 解綁後舊快取仍存在
- 重新綁定後立即登入
- `login -> semi-annual-review -> review-form`
- `admin-bindings`
- `permissions`
- `rating-management`

若沒有跑完，不得宣稱已修復。

## 還原與回切矩陣

任何 Firebase 回切前，至少驗證：

- 主要頁面樣式是否符合目標版本
- 後台入口是否存在
- 管理者可見性是否符合預期
- 非管理者是否被正確限制
- 登入與表單流是否正常

先在 preview 驗證，再決定是否回切 live。

## 刪除與清理規則

對以下路徑預設禁止清理：

- `/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app`
- 承載 `個人app` 的 OneDrive 本機快取
- `repair-website` live 相關檔案
- 正式資料庫導出與備份資料

除非使用者明確批准到「精確路徑」層級。

## 最低回報格式

高風險任務最少要回報：

1. 權威來源
2. 當前階段：唯讀或改動
3. 將改動的精確目標
4. 已建立的回復點
5. 已完成的驗證矩陣
