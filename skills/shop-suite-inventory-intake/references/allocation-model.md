# 慈馨進銷存分派資料模型（shop_suite_inventory / shop_suite_catalog）

## 由來與權威來源

前台管理頁（`app.js` 目錄欄「倉庫分派」、行內 allocation 輸入）透過 Callable Function `manageShopCommerce` 寫入；函式原始碼：
`repair-website/q-villa-deploy/shop-suite-commerce-functions/src/shop-suite-commerce.mjs`（`PREFIX = artifacts/default-app-id/public/data/`）。
`fast_intake.py` 自 v2.4 起用 Firestore REST `documents:commit` 重現同一寫入語意。

商品集合 `shop_suite_products` **不含任何分派欄位**——只建商品不代表已分派。

## 集合與欄位

| 集合 | 文件 ID | 欄位 |
|---|---|---|
| `shop_suite_inventory/{productId}` | 與商品同 ID | `version`（整數，每次寫入 +1）、`balances` map、`updatedAt`（serverTimestamp） |
| `shop_suite_catalog/{productId}` | 與商品同 ID | `published`（bool）、`price`、`unit`、`available`（線上可售量）、`imageUrl`、`updatedAt` |

`balances.<locationId>`：`onHand`（現貨）、`reserved`（訂單保留，不可被分派調低）。

固定位置 ID：`online-store`（線上商店）、`cixin-welfare`（慈馨福利社）、`warehouse-main`（主倉庫）；`shop_suite_commerce/settings` 可另加自訂倉庫（kind=storage），其 onHand 原樣保留。

## 寫入規則（仿 Function 的 saveProductAllocation）

1. **總量守恆：** `products.stock == Σ balances.*.onHand`。Function 在 `writeInventory` 檢查，不一致報 `INVENTORY_PROJECTION_MISMATCH`。
2. **主倉承接剩餘：** `main = total - online - welfare - otherStorage`；不得 < 0，也不得 < 主倉 reserved。
3. **通路保留保護：** `online >= online.reserved`、`welfare >= welfare.reserved`。
4. **其他自訂倉庫不動。**
5. **版本：** inventory 每次 `version + 1`。管理頁用 version 樂觀鎖；REST 路徑用文件 `updateTime` 當 `currentDocument` 條件。
6. **自動上架：** 線上 onHand > 0 → catalog 投影 `published=true`、`available = online - online.reserved`（transfer 進 online-store 也會自動上架；線上歸零不會自動下架）。
7. **原子性：** 商品文件 + inventory + catalog + operation marker 必須在**同一個** `documents:commit`；Firestore mutation 不得通用 HTTP 盲重試（retries=1）。
8. `shop_suite_inventory_movements/{commandId}` 紀錄由 Function 建立；REST 路徑不寫 movements（非驗證條件）。

## initialize 語意

未初始化的商品第一次分派等同 Function 的 `initialize` + `saveProductAllocation`：
balances 初值為所有位置 onHand=0、warehouse-main=商品 stock，再套本次分派（create 用 `currentDocument.exists=false`）。

## fast_intake.py 實作對應

- `plan_allocation(stock, allocation, inventory)`：守恆與保留量檢查，回傳 online/welfare/main/other 與所有固定位置的 reserved。
- `prepare_allocation(item, product_id, target, client)`：先正規化既有 balances，拒絕負數、reserved 超過 onHand、或既有分派總量與商品 `stock` 不一致；再組三位 balances 與 version+1。
- 更新既有商品只要 `stock` 將改變，就必須明確提供 allocation；無論 inventory 帳目前存在與否，preflight／正式寫入都在圖片上傳或 Firestore commit 前拒絕缺少 allocation 的總庫存更新，以防並行操作在兩次讀取間建立分派帳造成守恆破壞。庫存量不變的更新可保留現況。
- `build_inventory_fields` / `build_catalog_fields`：typed Firestore fields。
- `write_product(..., request_fingerprint=, inventory_write=, catalog_write=)`：同一 commit 追加 inventory（帶 updateTime 樂觀鎖或 exists=false）、catalog（set 語意）與帶 request fingerprint 的 operation marker。
- `--preflight`：讀取既有商品；凡有 allocation 或 update 計畫都必讀相關 inventory，檢查現況守恆與寫入前的分派安全條件，若有 allocation 則輸出 online/welfare/main/other 與 reserved 投影；不寫入。
- 寫後回讀：逐項核對所有 `balances` 的 onHand/reserved、其總和與 `products.stock`、inventory version，以及 catalog 的 published/available/price/unit。
- CLI：`--allocate-online N`、`--allocate-welfare N`；manifest：`allocateOnline`、`allocateWelfare`。
- `--verify-product-id` 回傳固定三處 allocation 與 catalog 上架狀態；涉及自訂倉庫或 reserved 的正式操作，仍須以寫後完整回讀為證。

## 驗證要求

此處是程式版本驗收，不是每筆建檔都重新執行。維護者應依 `verification-gates.md` 保存 `references/release-validation.json` 與腳本 SHA-256；相同且已驗收的版本可直接走日常建檔流程。沒有紀錄時保留「驗收未知」，不得自行推定通過。

每次修改 `fast_intake.py` 後，都必須重新通過 `verification-gates.md` 的完整閘門：靜態／單元測試、真實圖片 dry-run、唯讀 preflight、已知商品回讀、獨立程式審查，再能執行首次正式分派。
