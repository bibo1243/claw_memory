# 進銷存快速腳本參考

## 路徑

```text
~/.hermes/skills/productivity/shop-suite-inventory-intake/scripts/fast_intake.py
```

預設專案：`repair-website-20251213-v2`  
預設 Storage bucket：`repair-website-20251213-v2.firebasestorage.app`

腳本使用目前已授權的 `gcloud` 帳號取得一次性 access token，不保存密碼或權杖。

## Operation ID（所有正式寫入必用）

每個 Telegram 來源事件在任何遠端副作用前先固定 `operationId`：

- 相簿：`telegram:{chat_id}:{user_id}:media:{media_group_id}`
- 單張／文字補貨：`telegram:{chat_id}:{user_id}:message:{message_id}`
- 若無法取得平台 ID：產生 UUID 後先寫入 pending manifest／草稿。

同一事件重試必須沿用同一 ID；不同補貨事件不得重用。CLI 使用 `--operation-id`，manifest 使用 `operationId`。未傳時腳本只能產生本次程序 UUID，無法提供跨程序冪等，因此正式 Telegram 流程不得省略。

## 單筆新增

```bash
/opt/homebrew/bin/python3.14 \
  ~/.hermes/skills/productivity/shop-suite-inventory-intake/scripts/fast_intake.py \
  --name '衛生紙布包' \
  --quantity 23 \
  --unit '個' \
  --operation-id 'telegram:CHAT:USER:media:ALBUM' \
  --description '布製衛生紙套，方便收納與抽取衛生紙。' \
  --image '/absolute/path/photo1.jpg' \
  --image '/absolute/path/photo2.jpg'
```

常用選填參數：

- `--category '生活用品'`
- `--tag '收納'`（可重複）
- `--price 100`
- `--expiry-date '2027-12-31'`
- `--reduced-stock 2`
- `--unit-volume-liters 0.5`
- `--no-compress`：保留原圖；通常不要使用，預設壓縮較快。

## 既有商品更新

### 補貨／增加庫存

```bash
/opt/homebrew/bin/python3.14 \
  ~/.hermes/skills/productivity/shop-suite-inventory-intake/scripts/fast_intake.py \
  --action update \
  --stock-mode add \
  --product-id '衛生紙布包-98a58c25' \
  --operation-id 'telegram:CHAT:USER:message:MESSAGE' \
  --name '衛生紙布包' \
  --quantity 5 \
  --unit '個'
```

### 以目前盤點數量取代庫存

```bash
/opt/homebrew/bin/python3.14 \
  ~/.hermes/skills/productivity/shop-suite-inventory-intake/scripts/fast_intake.py \
  --action update \
  --stock-mode replace \
  --product-id '衛生紙布包-98a58c25' \
  --operation-id 'telegram:CHAT:USER:message:MESSAGE' \
  --name '衛生紙布包' \
  --quantity 20 \
  --unit '個'
```

更新時，未明確提供的分類、標籤、價格、備註、到期日與舊圖片會保留。

## 批次 JSON manifest

```json
[
  {
    "name": "復古電風扇",
    "quantity": 3,
    "unit": "台",
    "description": "復古風格桌上型電風扇。",
    "images": ["/absolute/path/fan-bottom.jpg", "/absolute/path/fan-front.jpg"],
    "action": "create",
    "operationId": "telegram:GROUP:USER:media:ALBUM"
  },
  {
    "name": "衛生紙布包",
    "quantity": 5,
    "unit": "個",
    "images": ["/absolute/path/tissue-cover.jpg"],
    "action": "update",
    "stockMode": "add",
    "productId": "衛生紙布包-98a58c25",
    "operationId": "telegram:GROUP:USER:message:MESSAGE"
  }
]
```

執行：

```bash
/opt/homebrew/bin/python3.14 \
  ~/.hermes/skills/productivity/shop-suite-inventory-intake/scripts/fast_intake.py \
  --manifest /tmp/shop-suite-batch.json
```

manifest 內的相對圖片路徑以 manifest 所在目錄為基準。

## 分派到線上商店／慈馨福利社

CLI：

```bash
... fast_intake.py \
  --name '口罩' --quantity 100 --unit '個' \
  --allocate-online 100 \
  --operation-id 'telegram:CHAT:USER:media:ALBUM'
```

manifest 欄位：`"allocateOnline": 100`、`"allocateWelfare": 20`（可並用；未給的一邊為 0）。

行為與限制：

- 寫入 `shop_suite_inventory/{productId}` 三位分派，主倉庫自動承接剩餘量。
- 商品、分派、上架投影與 operation marker 同一 commit 原子提交。
- 線上數量 > 0 時自動上架（`shop_suite_catalog` published=true）。
- 分派總量不得超過 `stock`；各位置 `reserved` 不可調低；其他自訂倉庫不動。
- 使用者說「分配到線上商店」但未給福利社數量時，預設全部放線上。
- 完成回報加欄位：線上／福利社／倉庫數量與上架狀態。

## 安全檢查

### 本機乾跑，不使用網路

```bash
.../fast_intake.py --dry-run --name '物品' --quantity 3 --unit '個' --image '/path/a.jpg'
```

### 唯讀授權與重複商品預檢

```bash
.../fast_intake.py --preflight --name '物品' --quantity 3 --unit '個' --image '/path/a.jpg'
```

### 回讀既有商品及全部圖片

```bash
.../fast_intake.py --verify-product-id '商品-ID'
```

## 固定行為

1. 所有本機欄位與圖片存在性檢查都在遠端副作用前完成。
2. 一次取得權杖、一次掃描商品集合，整批共用。
3. 名稱與單位先做 NFKC、大小寫與空白正規化，再以「名稱＋單位」精確去重。
4. 新增 ID 由正規化後的「名稱＋單位」確定性產生，再搭配 Firestore `currentDocument.exists=false`；不同群組同時新增相同商品時只能有一筆成功。建立時自訂不相符的 `productId` 會被拒絕。
5. 正式寫入必須有穩定 `operationId`；商品文件與 operation marker 用 `documents:commit` 原子提交。
6. Firestore mutation 不走通用盲重試。回應遺失先查 marker；存在即成功，marker 也不明時保留圖片與 operation ID。
7. 更新使用 `currentDocument.updateTime` 樂觀鎖；只有真正競態才重新讀取、重新核對名稱＋單位身份、重算並有界重試一次。
8. 圖片預設以 `sips` 壓至長邊 1600px、JPEG 76%，最多四張並行；object path 由 operation、序號與內容 hash 確定產生。
9. Storage upload 回應遺失先查 metadata；清理逐張 best-effort，DELETE 必須帶 generation precondition，generation 不明時禁止刪除。
10. 寫入後回讀商品名稱、單位、庫存，並逐張檢查 Storage 大小與 MIME type。
11. manifest 逐筆驗證；一筆非法資料、圖片或執行失敗不阻塞其他可安全處理項目。
12. `productId` 只允許單一 document segment；更新時 `productId` 命中的商品名稱＋單位也必須與輸入一致；Firestore 分頁 token 重複時立即終止。

## 回傳碼

- `0`：全部成功，或唯讀／乾跑檢查成功。
- `1`：授權、網路、參數或其他致命錯誤。
- `2`：批次部分失敗、重複商品或待人工判斷；成功項目仍會保留。

## 測試

```bash
cd ~/.hermes/skills/productivity/shop-suite-inventory-intake
/opt/homebrew/bin/python3.14 scripts/test_fast_intake.py
/opt/homebrew/bin/python3.14 -m py_compile scripts/fast_intake.py
```
