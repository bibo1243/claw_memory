# 詢價 manifest

## 格式

一般詢價預設使用 `maxMatchLevel: "category"`。這代表先用同款，來源不足時可納入相似品與一般同類商品；只有使用者明確要求完全同款時才設為 `exact`。

```json
{
  "product": {
    "name": "Arnold Palmer 純棉毛巾",
    "brand": "Arnold Palmer",
    "variant": "粉紅色，約 13 × 30 吋",
    "condition": "new",
    "quantity": 1
  },
  "maxMatchLevel": "category",
  "offers": [
    {
      "source": "大型生活通路",
      "seller": "通路自營",
      "url": "https://example.com/towel",
      "observedAt": "2026-08-24T09:30:00+08:00",
      "price": 99,
      "shipping": 0,
      "fees": 0,
      "currency": "TWD",
      "packQuantity": 1,
      "matchLevel": "category",
      "inStock": true,
      "condition": "new",
      "memberOnly": false,
      "couponRequired": false,
      "evidence": "direct"
    }
  ]
}
```

## 比較層級

| 值 | 說明 | 毛巾範例 |
|---|---|---|
| `exact` | 同品牌、同型號或幾乎同規格 | 同款 Arnold Palmer、同尺寸單條毛巾 |
| `similar` | 用途、材質與主要規格相近 | 其他品牌、尺寸相近的單條純棉毛巾 |
| `category` | 一般同類商品 | 一般單條毛巾行情 |

`maxMatchLevel` 決定可接受的最寬層級：

- `exact`：只接受 exact。
- `similar`：接受 exact、similar。
- `category`：三種都接受；Gary 的一般詢價預設值。

舊 manifest 的 `exactMatch: true/false` 仍可使用：`true` 視為 exact，`false` 視為不相符並排除。新資料優先使用 `matchLevel`。

## 欄位規則

### product

| 欄位 | 必填 | 說明 |
|---|---|---|
| `name` | 是 | 商品名稱或可辨識的大類 |
| `brand` | 建議 | 品牌；一般同類比較可不同品牌 |
| `model` | 有型號時建議 | 原商品型號，不要求所有候選相同 |
| `variant` | 建議 | 容量、尺寸、顏色、版本與入數 |
| `condition` | 是 | 預設 `new` |
| `quantity` | 是 | 使用者要買或比較的數量 |
| `maxMatchLevel` | 是 | 一般詢價填 `category` |

### offers

| 欄位 | 必填 | 說明 |
|---|---|---|
| `source` | 是 | 官網或通路名稱 |
| `seller` | 市場平台時是 | 實際賣家／旗艦店 |
| `url` | 是 | 可回讀商品頁；摘要仍填落地 URL |
| `observedAt` | 是 | 含時區 ISO 8601，例如 `+08:00` |
| `price` | 是 | 頁面商品價，不含運費／必要費用 |
| `shipping` | 是 | 已確認運費；免運填 0，未知不可冒填 0 |
| `fees` | 是 | 稅金或必要費用，無則 0 |
| `currency` | 是 | `TWD`、`USD` 等 |
| `exchangeRateToTWD` | 外幣時是 | 同時間 1 單位外幣兌 TWD 匯率 |
| `packQuantity` | 是 | 該售價包含幾個最小庫存單位 |
| `matchLevel` | 是 | `exact`、`similar` 或 `category` |
| `inStock` | 是 | 當下可購買 |
| `condition` | 是 | `new`、`used` 或 `refurbished` |
| `memberOnly` | 是 | 是否需會員資格 |
| `couponRequired` | 是 | 是否需領券／輸入碼 |
| `evidence` | 是 | `direct`、`manual` 或 `search-snippet` |

## evidence 分級

- `direct`：工具成功讀取當下商品頁。
- `manual`：使用者提供可核對的頁面截圖或明確價格證據。
- `search-snippet`：只有搜尋摘要；可列入選單作網路參考行情，但不算直接核實來源。

## 執行

```bash
/opt/homebrew/bin/python3.14 \
  ~/.hermes/skills/productivity/product-price-inquiry/scripts/quote_price.py \
  --input /tmp/product-quote.json --pretty
```

回傳碼：

- `0`：至少兩個不同網域的 verified 來源。
- `2`：只有一個或沒有 verified 來源；仍輸出可讀 JSON，可整理成參考選項。
- `1`：manifest 格式錯誤或無法讀取。

輸出欄位：

- `comparisonLevelUsed`：本次實際使用的最寬比較層級。
- `approximate`：使用 similar/category 時為 true。
- `referencePriceTWD`：該候選組的中位數建議價。
- `needsReview`：同款價差達 50%、相似品達 75%、一般同類達 100% 時為 true，應拆分方案或人工核對。

詢價完成後使用 `clarify` 顯示最多四個可點選選項；選項文字包含商品類型、行情區間與建議價。使用者點選後才把該價格用於建檔或改價。
