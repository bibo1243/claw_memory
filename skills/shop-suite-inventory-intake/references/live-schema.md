# 慈馨進銷存線上資料結構

## 目標系統

- 管理頁：`https://repair-website-20251213-v2.web.app/shop-suite/admin`
- Firebase 專案：`repair-website-20251213-v2`
- Firestore 集合：`artifacts/default-app-id/public/data/shop_suite_products`
- 分派庫存集合：`artifacts/default-app-id/public/data/shop_suite_inventory`（文件 ID 與商品相同）
- 線上商店上架投影：`artifacts/default-app-id/public/data/shop_suite_catalog`（`published`、`price`、`unit`、`available`、`imageUrl`、`updatedAt`）
- Storage bucket：`repair-website-20251213-v2.firebasestorage.app`
- 圖片路徑：`shop_suite/products/<productId>/<operation-hash>-<image-index>-<content-hash>`

不得誤用根層的 `shop_suite_products`；線上商品位於上述巢狀集合。

## 權限

管理頁只允許已驗證的 Google owner 帳號 `bibo1243@gmail.com` 與設定中的 owner UID。直接 REST 操作可使用本機已授權、對該專案具有必要 IAM 權限的 `gcloud` 帳號。

不得為了方便建檔而降低 owner 檢查、修改 Firestore／Storage rules，或要求使用者透過 Telegram 傳送密碼、OTP、cookie、API key、token、service-account private key。

## 商品欄位

| 網站欄位 | Firestore 欄位 | 規則 |
|---|---|---|
| 商品名稱 | `name` | 必填；身份不清楚時集中詢問一次 |
| 單位 | `unit` | 必填；依物品類型採自然單位 |
| 到期日 | `expiryDate` | `YYYY-MM-DD`；無資料可留空 |
| 原進貨量 | `initialStock` | 必填整數 |
| 減少量 | `reducedStock` | 未領用時為 `0` |
| 剩餘量 | `stock` | `max(0, initialStock - reducedStock)` |
| 單位體積（公升） | `unitVolumeLiters` | 未知時使用站台相容空值 `0` |
| 分類階層 | `category` | 優先沿用現有 taxonomy |
| 標籤階層 | `tags` | 使用現有標籤，避免近似重複 |
| 價格 | `price` | 站台要求數字；未知時使用相容空值 `0`，但商品文案不需寫「價格未提供」 |
| 短標語 | `tagline` | 通常留空或保留既有值 |
| 備註 | `description` | 簡短、自然、可直接給顧客看的商品介紹 |
| 舊圖片欄位 | `image`、`images` | 直接 REST 寫入時保持空值 |
| 受保護圖片 | `imagePath`、`imagePaths` | 保存 Storage object path |
| 建立／更新文字時間 | `createdAtText`、`updatedAtText` | ISO 8601 UTC 字串 |

## 分派庫存（shop_suite_inventory）

文件 ID 與商品相同，由 `manageShopCommerce` Cloud Function 或 fast_intake.py `--allocate-online/--allocate-welfare` 寫入：

| 欄位 | 規則 |
|---|---|
| `version` | 從 1 起，每次變更 +1；寫入時以文件 `updateTime` 當樂觀鎖前置條件 |
| `balances.<locationId>.onHand` | 該位置現貨量（整數 ≥ 0） |
| `balances.<locationId>.reserved` | 該位置已被訂單保留量，不可被分派調低 |

內建位置 ID：`online-store`（線上商店，kind=sales）、`cixin-welfare`（慈馨福利社，kind=sales）、`warehouse-main`（主倉庫，kind=storage）。

守恆鐵律（管理頁 `saveProductAllocation` 與腳本共用）：`stock == 總分派量`；`warehouse-main = stock - 線上 - 福利社 - 其他自訂倉庫`。違反時 Cloud Function 會以 `INVENTORY_PROJECTION_MISMATCH`／`INSUFFICIENT_STOCK` 拒絕後續寫入，因此任何直接寫入都必須維持此等式。

商品存貨語意：`initialStock`/`reducedStock`/`stock` 是「總量帳」，分派是「位置帳」——分派不改變總量，只移動位置。

## 新增與更新

- 新增使用完整商品資料，並加上 `currentDocument.exists=false` 防止重複 ID。
- 更新採 merge／update mask，只改已確認欄位並保留其他資料。
- 補貨使用 `stockMode=add`：增加 `initialStock`，保留 `reducedStock`，重新計算 `stock`。
- 盤點總數使用 `stockMode=replace`：以使用者指定數量取代該次庫存基準。
- 更新時保留既有 `createdAtText`、圖片、分類、標籤、備註及未指定欄位。

## 圖片

- 預設壓縮後上傳，減少 Telegram 原圖造成的延遲。
- Firestore 只保存 object path，不保存 base64 或公開下載網址。
- 上傳後讀取 Storage metadata，確認 object path、size 與 `contentType`。
- metadata PATCH 必須帶 `Content-Type: application/json`。

## 驗證完成條件

只有同時滿足下列條件才能回報「建檔完成」：

1. Firestore 文件可回讀。
2. 商品名稱、單位、原進貨量、減少量與剩餘量符合預期。
3. 每張新圖片的 Storage object 存在且大小大於 0。
4. 回覆包含新增／更新、商品名稱、數量、單位與資料 ID。
