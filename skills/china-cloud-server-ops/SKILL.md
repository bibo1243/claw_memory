---
name: china-cloud-server-ops
description: 大陸可用雲伺服器（騰訊/阿里輕量等）選購比較、兩岸連線區域決策、ICP 備案判斷，與把靜態個人 app 部署到自有 VPS 的作業流程。
---

# 大陸雲伺服器選購與部署

## 觸發時機
- Gary 要選購/續約大陸可用的雲服務、比較 CP 值、選機房區域
- 問「兩岸連線速度」「要不要備案」「大陸開能不能用 X 服務」
- 把個人 app（純靜態前端）部署到自有 VPS（非 Firebase Hosting 路線）

## 區域決策（2026-10 查證）
| 區域 | 台灣延遲 | 大陸延遲 | 備案 |
|---|---|---|---|
| 大陸區（廣州/北京/上海） | 40~70ms 可接受 | 極快 | 綁域名開 80/443 才要；走 IP/非標準埠的 API、機器人、內部系統免 |
| 香港區 | 30~50ms 極快 | 不保證（見 Pitfalls） | 免 |

- 「大陸使用者為主、兩岸都要快」→ 大陸區；「免備案最省事、大陸只是偶爾連」→ 香港區（須接受跨境警語）。
- 別被「大陸＝一定要 ICP 備案」嚇退：只有域名+80/443 對外網站才要，且備案需大陸手機號收驗證碼。

## 價格查證方法（搜尋引擎不可靠）
- 直接 curl 官網頁面，價格在內嵌 JSON：
  `re.findall(r'"pricings":\{"price":"([\d.]+)".*?"approximation":"([^"]*)"', html)`；
  規格（2核/SSD/Mbps/流量包）在每個價格前 ~700 字元的 DOM 文字裡。
- 產品頁（/product/lighthouse）有常規列表價＋兩個分頁（中国内地地域／中国香港及其他境外地域）；活動頁（/act/pro/lighthouse）有新戶價與多年鎖價。
- Bing/DDG 的中文查詢常回完全無關結果，別浪費輪次；mojeek 等也常空手。

## 購買流程要點
- 實名認證：台灣身分走「境外人士」通道，證件用台胞證/護照；偶爾卡人工審核 1~2 天。備案路徑＝騰訊國際站（免大陸實名、純信用卡，價略高）。
- 「自动生成密码」的 root 密碼寄站內信（控制台右上角信封圖示），附公網 IP。
- 「购买时长」不在套餐卡片旁，在頁面更下方／訂單確認頁；官方 FAQ：包年包月可買 1 個月~5 年。
- 續費陷阱：阿里雲首年特價、續費翻數倍（實查 59→420、2498→2500 檔）；騰訊較善良且有 3 年鎖價。長期用＝首購就鎖最長。

## 部署靜態 app 到 VPS 的 recipe
1. 上傳前排除：`*.test.mjs`、`*.browser.test.mjs`、`*.fixture.html`、`*-preview.html`、`_restore_safety/` 等測試與備援檔。
2. Nginx：root 指向目錄、`gzip on`（js/css/svg/json）、靜態資源 `expires 7d`、index.html 不快取。
3. 防火牆兩層都要開：騰訊主控台實例的「防火牆」分頁（預設僅 22/80/443）＋主機內 ufw/firewalld——只開一層會白做工。
4. SSH 加固：上傳公鑰、關 PasswordAuthentication；首次連線用站內信密碼，設完就換金鑰。
5. 驗證：台灣 `curl -I http://IP` 拿 200；大陸品質請大陸側實測一次才算數。

## 大陸網路限制（架構決策前必查）
- Firebase 全家（googleapis.com/gstatic.com/firebaseio.com/firebasestorage）被牆：App 本體靜態檔可部署，但「登入＋雲端同步」對大陸使用者失效；有 localStorage 離線層的 app 仍可單機記錄。
- 個人 app 若要兩岸同步，後端需換大陸可達服務——自架於這台 VPS 是候選方案。

## 工作方式（Gary 偏好）
- 購買/設定類 GUI 流程：直接給「點哪裡」的編號清單，比為了代操作安裝 GUI 自動化（cua-driver/AppleScript）快得多——不要花好幾輪裝自動化工具，直接文字引導，Gary 自己點。
- Gary 用截圖溝通購買頁：vision_analyze 429 時改用 screenshot-forensics 的 OCR（zh-Hant+en-US），規格、價格、頁面警語都讀得到。

## Pitfalls
- ⚠️ 騰訊輕量「香港」全部套餐（新客专享/入门/通用/锐驰）2026-10 起帶警語：「本套餐無法保障中国内地与香港之间的跨境公网质量」——內地優化線路已下架，不要再說「香港＝大陸也快」。
- OCR 讀購買頁時，頁面內嵌的注意事項文字（如跨境警語）常是決策關鍵，別只讀規格表。
- execute_code 內呼叫 terminal()：路徑含空格/中文時用 `shell_quote()`；用 json.dumps() 包路徑會產生 `\u` 轉義，grep 會找不到檔案。
- AppleScript 對 Chrome 的 osascript 可能直接逾時（TCC 權限未授），不要重試同一條路，改文字引導。

## references
- `references/tencent-lighthouse-2026-10.md`：當時實查價目、頁面抓取結構、Gary 的購買決策。
