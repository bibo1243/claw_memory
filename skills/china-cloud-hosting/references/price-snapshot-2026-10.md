# 價格快照：2026-10-02（來源：官網即時抓取）

> ⚠️ 價格會過期。引用前先確認日期，超過 3~6 個月建議用 SKILL.md 裡的方法重抓。

## 騰訊雲輕量應用伺服器（Lighthouse）

### 常規售價（cloud.tencent.com/product/lighthouse）
| 規格 | 月價 | 年價（折扣） |
|---|---|---|
| 2核2G 4M | 45 元/月 | 459 元/年（85折） |
| 2核2G（高頻寬版） | 50 元/月 | 510 元/年（85折） |
| 2核4G 7M | 100 元/月 | 1020 元/年（85折） |
| 4核8G 12M | 245 元/月 | 2499 元/年（85折） |
| 4核4G 3M（高峰值帶寬 200Mbps 促銷檔） | 45 元/月 | 459 元/年（85折） |
| 4核8G 10M（高峰值帶寬） | 230 元/月 | 2346 元/年（85折） |

其他同頁：雲硬碟 35~296 元/月（7折）、物件儲存 16.8~170.83 元/月。

### 廣州區結帳頁套餐（buy 頁實見，Gary 2026-10-02 購買當下）
新客專享型六檔：40元/月（2核2G 3M/200GB流量）、48元/月（2核2G 4M/300GB）、**65元/月（2核4G 5M/500GB流量/60GB SSD）**、75元/月（2核4G 6M/600GB）、210元/月（4核8G 10M）、305元/月（4核16G 12M）。Gary 實際購買 65 元檔（年繳）。台灣 ping 廣州約 150-170ms。

### 香港區跨境警語（重要）
香港套餐（新客專享/入门/通用/锐驰各 tab）結帳頁均標示「**本套餐無法保障中國內地與香港之間的跨境公網品質，跨境連接時可能出現較大網路延遲和丟包，僅適用面向海外客戶且對跨境網路品質要求低的業務**」——「兩岸都快」需求不能只看理論線路，推薦香港前必先問使用者大陸端存取是否關鍵；若是，改推大陸區（見上）。

### 新用戶特惠（cloud.tencent.com/act/pro/lighthouse）
- **輕量 4核4G3M 新用戶首年 109 元/年**（頁面 hero 文案）
- 國內套餐實例續費低至 5.5 折
- 3 年鎖價方案存在：輕量 2核2G5M - 3年、2核4G6M - 3年、4核8G10M - 3年、4核16G12M - 3年、4核8G12M - 3年、4核16G14M - 3年（個別結算價在購買頁）
- 域名低至 1 元/年（搭售促銷）

## 阿里雲 SWAS（aliyun.com/product/swas、/minisite/goods）
- 頁面全 JS 渲染，curl 抓不到結算價；可見規格文字：e 實例 2vCPU 0.5GiB~2vCPU2GiB 起步、最大 4vCPU16GiB；SWAS 2vCPU 4GiB 起步、最大 16vCPU64GiB
- 促銷頁可見：¥39/月（標價 59）、¥89/月（標價 179）、¥300/月（標價 498）；**續費價可見 ¥420 與 ¥2500 兩級距**
- 業界知名的「e 實例 99 元/年 2核2G3M」促銷本次未能在靜態頁確認，需登入後在優惠專區驗證

## 抓取指令（可重跑）
```bash
# 騰訊雲常規價（價格嵌在 HTML/JSON）
curl -sL "https://cloud.tencent.com/product/lighthouse" -H "User-Agent: Mozilla/5.0" -o /tmp/tc.html
# 騰訊雲新用戶特惠（靜態 HTML 含「N核NGNM → XX元」）
curl -sL "https://cloud.tencent.com/act/pro/lighthouse" -H "User-Agent: Mozilla/5.0" -o /tmp/tcact.html
# 阿里雲（只能拿到規格文字，結算價拿不到）
curl -sL "https://www.aliyun.com/product/swas" -H "User-Agent: Mozilla/5.0" -o /tmp/aly.html
```
解析時：regex 抓 `"pricings":{"price":"([\d.]+)","unit":"元/月"` 並回溯前 500~700 字元找「N核NG／帶寬 M／流量包」脈絡；特惠頁直接抓 `(?:2|4)核\dG\d+M[^元]{0,200}?(\d{2,5})元`。

## 搜尋引擎教訓（本次實測）
- Bing 中文查詢（bing.com 與 cn.bing.com）回傳 AI 過濾後的無關結果（Google Earth 支援頁等）
- DuckDuckGo html 端點對中文詞回傳空結果頁
- Tavily 缺 TAVILY_API_KEY（環境問題，可 `hermes` 設定或註冊 tavily.com 補上）
- **結論：大陸雲廠商官網頁面本身就是最好的資料源，curl 直抓＋regex 解析最可靠**
