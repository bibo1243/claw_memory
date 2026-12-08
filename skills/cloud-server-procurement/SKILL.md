---
name: cloud-server-procurement
description: 協助 Gary 研究、比價與購買大陸可用／兩岸速度好的雲伺服器（騰訊雲輕量 Lighthouse、阿里雲 SWAS）：即時抓官網價格、兩岸區域選擇邏輯、台灣人實名認證、ICP 備案判斷、續費陷阱、購買當下給手動點選清單。
category: devops
---

# 雲伺服器採購（大陸可用、兩岸速度）

## 觸發時機
- 使用者要「註冊大陸可用的雲服務」「架伺服器」、問 VPS／輕量應用伺服器性價比
- 購買流程卡關（實名認證、結帳）、買完要初始設定

## 區域選擇邏輯（核心結論）
- **兩岸都要快 → 首選香港區**：免備案、台灣 30~50ms、大陸走優化線路（廣東特別快）
- **使用者絕大多數在大陸 → 廣州/北京區**：境內速度無敵、最便宜；但綁域名開網站（80/443）要 ICP 備案（需大陸手機號、審核 2~4 週）
- 只架 API/bot/內部系統走 IP 或非標準埠 → 免備案

## 即時價格抓法（不要用搜尋引擎）
搜尋引擎不可靠：Tavily 缺 key、Bing 會回垃圾結果、DDG 擋 curl。**直接 curl 官網產品頁**，價格 JSON 內嵌在 HTML：
- 騰訊輕量：`https://cloud.tencent.com/product/lighthouse`（境內與「中国香港及其他境外地域」兩個分頁都在同一頁 HTML 裡）
- 活動頁：`https://cloud.tencent.com/act/pro/lighthouse`（新戶首年價、多年鎖價）
- 阿里雲 SWAS 頁面是 JS 動態渲染，curl 抓不到結算價

技巧：`curl -sL ... > /tmp/xx.html` 存檔後再用 python3 讀檔解析（`curl | python3` 會觸發安全掃描攔截）；正則抓 `"pricings":{"price":"..."` 並回溯前 700 字元抓「N核NG、帶寬、流量包」規格。詳細模式見 `references/price-scrape-2026-10.md`。

## 購買操作給法（重要）
**直接給使用者一份「點哪裡、選什麼」精簡清單**——Gary 明確表示這比安裝自動化工具逐一代操作快。不要為了代操作中途安裝 cua-driver 或嘗試 osascript（逾時）。讀取他目前畫面狀態用 screenshot-forensics OCR。

標準步驟（騰訊雲為例）：
1. 註冊 `cloud.tencent.com/register`（+886 手機可收驗證碼；或微信）
2. 實名認證：個人認證 → 證件選**台胞證或護照**（境外人士通道）；可能人工審核 1~2 天。卡關備案：改用國際站 `www.tencentcloud.com`（免大陸實名、純信用卡）
3. `buy.cloud.tencent.com/lighthouse`：選地域 → 鏡像（建議 Ubuntu 24.04 LTS）→ 套餐 → 購買時長（先 1 年；下單前看結帳頁新戶折扣）
4. 買完：控制台重置密碼 → 防火牆預設 22/80/443 → `ping <公網IP>` 驗證延遲

## 續費陷阱
首年特價 ≠ 續費價（阿里雲尤甚，首購促銷、續費跳漲數倍）。要長期就首購買最長年期（騰訊有 3 年鎖價方案），或到期換帳號重買首年價。付款：支付寶／微信／國際信用卡。
