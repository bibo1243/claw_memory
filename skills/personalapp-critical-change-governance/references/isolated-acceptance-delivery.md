# 隔離篩選匯出與備份還原：驗收清單

## 交付順序與最低證據

先建立可開啟的頁面及一條最小垂直切片，再擴充測試。每條路徑均保存真實執行輸出；只有核心測試通過、瀏覽器仍為 RED 時，結論是部分實作而非已完成版本。目錄索引 HTTP 200 不是測試入口。Playwright launch 成功也不是 UI 驗收。

最少交付：實作原檔、基線來源／hash、差異檔、啟動與重跑命令、隔離方式、可操作 URL、瀏覽器測試輸出、實際下載範例、網路紀錄、完成／未完成矩陣。未驗證的檔案或 screenshot 不列為已有證據。

## 篩選與 CSV

- 預覽、匯出共用資料層篩選結果，而不是從當頁 DOM 收集列。合成資料量必須超過分頁／虛擬渲染視窗，測出「全部匹配」與「目前顯示」的差別。
- 測名稱、ID、分類、位置／標籤、庫存狀態及組合條件、零匹配、清除條件；全庫存匯出必須明確忽略當前篩選。
- 以現役程式確認 stock／initialStock／reducedStock 的 fallback 語意；不同單位分開加總，不把瓶、包、個混為一個總量。
- 用真正下載 bytes 驗證 UTF-8 BOM；用 CSV parser 讀回引號、逗號、換行；防護 =、+、-、@ 及前置空白／控制字元的公式注入。不要僅以 split newline 計算含多行欄位的筆數。

## 備份與驗證

- 先定義支援範圍；隔離自訂 schema 與正式 DB 匯出不可混稱。例：products、inventory、catalog、orders、transactions、taxonomy 六種集合仍不等於所有正式資料。
- 包含 schemaVersion、backupTime、scope、集合 counts、穩定 ID、關聯與 metadata+payload 的 canonical SHA-256。Checksum 是完整性檢查，不是來源認證，不能當授權依據。
- 圖片若只有路徑引用，明示不含 bytes、無法獨立完整復原圖片；不得稱完整災難復原備份。
- 預檢尺寸上限、JSON、版本、範圍、checksum、筆數、重複 ID、商品與訂單關聯、庫存與 reserved 範圍及適用的數量守恆。
- 負向測試分兩層：未重算 checksum 的竄改應被擋；重新計算 checksum 後的非法資料仍須被 schema／關聯檢查擋住，避免所有測試只碰到同一個 checksum gate。

## 還原與一致性

- 預覽各集合新增／覆蓋／刪除 ID，提示目前資料與備份不同；要求明確確認，不把還原誤做補貨或逐項累加。
- 提交前保存目前一致性資料的回復備份；還原資料與回復點採單一原子交易／等效提交，測中途失敗、儲存失敗與重複執行。
- 綁定預覽時資料版本；使用者在預覽後修改、另一個連線修改或驗證 await 期間修改，提交應拒絕並要求重新預覽，不能覆蓋新變更。
- 單一 localStorage.setItem 可原子替換同 key 的 envelope，但讀取→比較→寫入不是跨分頁 CAS。若要聲稱支援跨分頁並行，須以 IndexedDB transaction、Web Locks 等適合手段協調所有寫入者並實測；單一 instance mock 不足以證明。
- 替換後重新讀取並比對內容、關聯、ID、數量；實際下載並驗證還原前備份也必須跑瀏覽器路徑。

## 隔離與授權邊界

純合成資料、獨立 namespace、無正式 SDK／憑證、loopback 與 CSP／request 紀錄共同證明隔離。不得把 localStorage 的角色切換視為後端權限；若另外要求維護模式，需區分純 demo 與真正阻擋 API。非本次需求不新增此功能。

## 2026-10-25 的續作線索（歷史狀態，非目前驗收）

- 工作目錄：`/Users/leegary/shop-suite-isolated-20261025`。當次保存 `original/`、`evidence/`、`app/core.mjs`、`app/fixture.mjs` 及 Node／Python browser 測試。
- 當次 Node 核心測試最後 exit=0；尚未建立 HTML／UI 接線，browser 僅 RED，沒有可操作測試版本。`http://127.0.0.1:18987/` 當時只是目錄服務，不保證仍運行。
- 當次唯讀解析到現役 release `20261022T115254Z-500f3b1`；這是歷史線索，後續需重新確認 service／symlink／adapter，不直接當作當前權威來源。
- 續作先檢查現有 artifact，再完成 UI→實際 CSV/JSON 下載→還原→回讀的 browser GREEN；不要重做一輪與交付無關的額外核心功能。
