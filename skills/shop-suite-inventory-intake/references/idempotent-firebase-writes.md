# Firebase 進銷存冪等寫入與不明確結果處理

## 適用情境

多個 Telegram 群組、使用者或程序會同時新增商品、補貨或上傳圖片，而且 Firestore／Storage 回應可能逾時或中斷。

## 核心風險

HTTP client 無法只靠例外判斷伺服器是否已提交：

- request 可能尚未到達伺服器。
- commit 可能已成功，但 response 在途中遺失。
- 對 `stockMode=add` 盲目重送會把同一批補貨計入兩次。
- 把不明確結果視為失敗並清圖，可能刪除已被 Firestore 文件引用的正式圖片。

`updateTime` precondition 只能防止其他操作覆寫 stale state，不能辨識「自己的上一個 request 其實已成功」。

## Operation ID 契約

每個來源事件在任何 Storage／Firestore 副作用前建立一個不可變 `operationId`：

- Telegram 相簿：使用 `chat_id + user_id + media_group_id`。
- 單張圖片或文字補貨：使用 `chat_id + user_id + message_id`。
- 若平台識別碼無法取得：先產生 UUID，寫回 pending manifest／草稿，再開始遠端操作；正式非 dry-run／preflight 模式缺少明確 `operationId` 時，腳本必須在取得 token 或使用網路前拒絕。
- 同一事件重試必須沿用同一 ID；兩次真正不同的補貨即使商品與數量相同，也必須使用不同 ID。
- Firestore 僅保存 SHA-256 operation key，不必暴露 Telegram 識別碼。

## Firestore 原子 commit

使用 `projects.databases.documents.commit`，一次原子提交兩個 writes：

1. 商品文件 create／update。
2. `shop_suite_products/{productId}/operations/{sha256(operationId)}` marker，帶 `currentDocument.exists=false`。

商品 write：

- create：`currentDocument.exists=false`。
- update：`currentDocument.updateTime=<剛回讀的 updateTime>`。
- update mask 只列實際寫回欄位，保留未知欄位。

Firestore mutation 必須 `retries=1`，不得經通用 HTTP retry 盲目重送。

## Commit 結果分類

| 情境 | Marker 查詢 | 處理 |
|---|---|---|
| commit 明確成功 | 存在 | 回讀並驗證 |
| response 遺失但 commit 已成功 | 存在 | 視為成功，不再加庫存、不清圖 |
| commit 明確失敗 | 不存在且收到確定性 precondition/validation error | 可按錯誤回報；operation-scoped deterministic image 仍須保留，因並行重試可能稍後提交引用 |
| 網路錯誤且 marker 強一致回讀為不存在 | 不存在 | 可使用同一 operation ID 安全重試 |
| marker 也無法查詢 | 未知 | 標記 uncertain，保留圖片與 operation ID，不得重送或清圖 |
| 圖片上傳後、atomic commit 前的第二次 marker 查詢失敗 | 未知 | 另一程序可能已提交並引用同一路徑；標記 uncertain，禁止清圖 |

再次執行同一 operation 前，必須在圖片上傳之前查 marker；存在時直接回讀商品與圖片，不得再次執行 `stockMode=add`。

## Storage 冪等與清理

- Deterministic object path 由 `operation hash + 圖片序號 + 原始圖片內容 hash` 產生；同一 operation 的並行 retry 會共用同一物件。`ifGenerationMatch=0` 只防覆寫 generation，不證明物件僅屬於本程序。
- Upload POST 使用 `ifGenerationMatch=0`，禁止並行程序覆寫已存在的確定性物件；response 遺失或物件已存在時先 GET metadata。
- Content-Type 由實際上傳檔案設定。metadata 存在且 size > 0 時視為 upload 已成功並繼續 metadata PATCH；metadata 404 代表 upload 未提交，可回報／重試；metadata 查詢失敗時保留 deterministic path，供同一 operation 後續恢復。
- 同一 operation 的 deterministic path 可能已被另一個並行 retry 讀取並提交引用；因此在任何上傳後錯誤（metadata PATCH 失敗、同批另一張失敗、Firestore 確定失敗或結果不明）都不得自動刪除此路徑。Generation precondition 只能阻止刪錯 generation，不能證明沒有其他文件引用；可能留下孤兒物件，安全優先於即時清理。
- 只有明確標示 `exclusive=true` 且保有 upload generation 的物件才能自動 DELETE，並使用 `ifGenerationMatch`；operation-scoped deterministic upload 一律標示 shared、不具 exclusive 資格。
- 多物件清理只處理 exclusive refs，逐項捕捉錯誤；單一刪除失敗不得阻塞其他 exclusive refs 或後續商品。
- Firestore commit 結果不明時，不能刪除任何可能已被文件引用的圖片。

## 永久測試不變量

1. Commit 已套用但 response 遺失：marker 恢復成功，商品只增加一次。
2. Commit 與 marker 查詢都不明，或上傳後第二次 marker 查詢失敗：圖片不刪除，結果帶 operation ID。
3. 同一 operation 已存在：在任何 upload 前停止，直接回讀。
4. 同一 operation 與相同圖片重跑：object paths 完全相同，即使本機檔名或 `.jpg`／`.jpeg` 副檔名不同也不變。
5. 不同 operation 即使商品、數量、圖片相同：marker 與 object paths 不同。
6. updateTime 真競態：重新讀取最新庫存，只進行一次有界重算重試。
7. Only explicitly exclusive objects may be deleted with their generation; shared deterministic operation paths remain untouched, even after a definite error.
8. Firestore mutation request retries remain fixed at 1; Storage create uses `ifGenerationMatch=0`, and DELETE additionally requires an exclusive ownership marker plus the upload generation.
9. A stock-changing update always requires explicit allocation (even when the current inventory document is absent), preventing a concurrent allocation from creating a ledger between preflight and commit.
10. After an updateTime conflict, reload both product and inventory and rerun allocation validation before the single retry, regardless of whether the first attempt had an inventory write.
11. Inventory balances and stock readbacks reject booleans, fractional numbers, and non-integer values; never use `int()` truncation as validation.
12. Formal writes without explicit reusable `operationId` are rejected before token/network access.
13. Product ID is a single document segment; repeated page tokens terminate immediately.
