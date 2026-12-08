# 公開訂單編號遷移參考

## 建議資料模型

- Firestore 訂單文件 ID：維持既有內部 ID（例如 `store-<request digest>`），供冪等、取消、留言與庫存 movement 引用。
- 新欄位：`orderNumber`，格式 `YYYYMMDD-NNN`。
- 每日 counter：使用獨立集合中的日期文件，例如 `shop_suite_order_sequences/20260917`，保存 `dateKey`、`nextSequence`、`updatedAt`。
- 舊資料：沒有 `orderNumber` 時，不做批次 migration；所有 view 以 `orderNumber || 原內部 ID` 顯示。

## 交易順序

1. 由後端在固定業務時區計算 `dateKey`，不要採用瀏覽器傳入日期。
2. 在 transaction 先讀既有訂單文件；若同一 `requestId` 已存在，直接回傳既有編號。
3. 讀取當日 counter，遞增序號並檢查 `001`–`999` 範圍。
4. 在同一 transaction 寫 counter、訂單 `orderNumber`、庫存預留與 movement。
5. 任一庫存或驗證失敗時，確認 counter 與訂單都沒有留下部分寫入。

## 顯示與 API 相容

後端可保留 API 的內部 `orderId` 回應供既有操作使用，另回傳 `orderNumber` 供成功提示；訂單 view 另提供 `orderNumber`。顧客端成功提示、訂單列表、明細、列印、管理端列表與 drawer 都應優先顯示 `orderNumber`，舊訂單 fallback 原 ID。所有 mutation 仍傳內部 `order.id`。

## 驗證清單

- 固定 UTC 時刻測試業務時區跨日邊界。
- 同一 request 並行重送：只有一張訂單、同一編號、只扣一次庫存。
- 多個不同 request 並行下單：編號唯一且尾碼依序為 `001`、`002`、`003`。
- 庫存不足或交易失敗：不增加 counter。
- 既有無 `orderNumber` 訂單：顧客端與管理端仍可查詢、取消、留言與列印。
- 部署前 preview / emulator；部署後讀回 Functions 與 Hosting 版本、雜湊及實際顯示引用。

## 測試命令注意

若專案的 `npm test` script 不轉送 positional arguments，使用 `node --test <target-file>` 執行 targeted 測試；完整測試另外執行並把既有 baseline failures 與本次新增失敗分開記錄。