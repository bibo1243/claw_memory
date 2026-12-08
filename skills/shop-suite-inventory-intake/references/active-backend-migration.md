# 現行資料來源核對與指定商品安全補入

## 適用情境

工具回報商品建檔成功，但使用者在正式進銷存後台搜尋不到；或使用者明確要求把舊系統的指定商品補入新系統。先查資料來源，不先當成快取、篩選或使用者操作問題。

## 可重用診斷流程

1. 唯讀檢查使用者實際後台網址的 HTML、app.js 及它載入的 SDK／adapter。網址仍在 Firebase Hosting，或檔名叫 firebase-firestore.js，都不代表資料仍在 Firestore。
2. 沿 adapter 追到真正的資料 API；核對舊建檔工具的實際目的地。驗證的目的地必須與後台讀取來源相同。
3. 在目前權威來源依商品 ID 及正規化的「名稱＋單位」雙重查重。舊庫存在只能證明舊庫存在；未登入 API 的 401 不能解讀為商品不存在。
4. 若使用者已授權補入，使用既有正式 API／維護匯入工具；必要時可透過已授權 SSH 做限定資料修復，但不修改權限、不偽造登入 session、不重設帳密。

## 本次實測的部署線索（2026-10-21，使用前重新核對）

- 正式直連後台：`https://106.55.18.124/shop-suite/admin`；舊 Firebase Hosting 入口不可當成等效來源，除非當下已實測其讀取路徑相同。從使用者截圖確認 host，並在同一 host 查 `/shop-suite/health`。可用 `systemctl show shop-suite-production -p MainPID --value` 後檢查該程序 `/proc/<pid>/fd/` 的 SQLite 開檔路徑來確認現役檔；唯讀 SQLite 以 `mode=ro` 開啟實際檔案，包含現行 WAL，不用 `immutable=1`。以商品 ID 與名稱／單位核對商品和 catalog；`sample-` 同名項目不可當成正式指定商品。
- `/shop-suite/sdk/firebase-firestore.js` 是自建相容層；`shared.js` 使用同源 `/shop-suite/api/`。資料請求為 POST `db/read`、`db/write`，需原生登入 session。
- 伺服器：`ubuntu@106.55.18.124`；本機已存在的 SSH 身份檔 `~/.ssh/tencent_lighthouse_claude.pem`（不讀取或輸出私鑰）。
- `systemctl show shop-suite-production -p WorkingDirectory -p ExecStart` 可重新定位現役服務。當次 WorkingDirectory 是 `/home/ubuntu/shop-suite-migration-20261008`。
- 正式資料：工作目錄下 `private/candidate.sqlite`；圖片：`private/objects/`。檔名包含 candidate 不代表預覽，須核對現役 systemd、runtime config 與 health。
- 生產服務 loopback 為 `127.0.0.1:18766`，當次 `/shop-suite/health` 回傳 `status=production`、`productionCutover=true`。
- 儲存層 `sqlite-store.mjs`：`documents(path PRIMARY KEY, collection_path, fields, source_update_time)`，fields 保留 Firestore typed JSON；可用 `SQLiteStore` 同生產語意讀取。
- `LocalImages` 位於 `local-images.mjs`，圖片本體保留原 `shop_suite/products/{productId}/{object}` 路徑；側錄 metadata 檔是 `<object>.private-metadata.json`。

## 限定商品補入的安全流程

1. 固定並持久化 operation ID、商品 ID 清單、來源 manifest；不得重試時換 ID，也不把修復解讀為再補一次貨。
2. 從舊來源唯讀匯出該商品的三份資料：
   - `artifacts/default-app-id/public/data/shop_suite_products/{id}`
   - `.../shop_suite_inventory/{id}`
   - `.../shop_suite_catalog/{id}`
   同時保存商品實際引用的圖片 bytes、原路徑、size、MIME、SHA-256。
3. 在新來源檢查 ID 與名稱／單位；任何同款、既有分派或 catalog 都不能盲目覆蓋。有重疊時先比較並決定合併範圍，保留新系統訂單 reserved 與現存庫存。
4. 寫入前以 SQLite backup API 建立一致性備份，**不能只複製執行中的主 .sqlite 而漏掉 WAL**。備份應與 operation ID 關聯。
5. 圖片先按原路徑加入；既有同路徑須逐位元雜湊相符才重用，不符就停。資料未提交時，不刪除可能正被另一程序引用的圖片。
6. 所有指定商品及其 inventory、catalog、operation marker 應在同一 `BEGIN IMMEDIATE` 交易內完成 create-only 寫入；鎖內再次檢查重複，遇既有資料就回滾，不使用 stockMode=add。保留原商品 ID、效期、價格、位置、圖片引用與原始欄位型別。
7. 重跑先查 marker，再回讀實際資料。marker 存在不是完整驗證的替代品，不能只印出 already committed 就宣稱商品照片可用。
8. 不替批次修復放寬權限或新開公開路由，也不為補資料重啟正常服務；SQLite/WAL 的正常讀取應能看見已提交結果。

## 完成驗證

以獨立程序／新連線讀取**正式服務使用的同一資料庫**，最好再走可用的授權 API／UI：

- 重現後台 query（當次是商品集合 `orderBy("name")`），確認兩筆實際出現在查詢結果中，而不只做 ID 直讀。
- 核對商品 name、unit、initialStock、reducedStock、stock、price、expiryDate、description／位置。
- 核對三個 location 的 onHand、reserved，分派總量等於商品庫存；catalog 的 published、available、price 與分派一致。
- 用現役 `LocalImages.file(path).download()`／`getMetadata()` 驗證 bytes 大小、MIME 與來源 hash，而不只查本地檔名是否存在。
- 查 production health。資料庫查詢已驗證不等於已人工操作 UI；回覆如實說明驗證層級。
- 完成回覆附可點擊後台網址、搜尋關鍵字、原商品 ID、數量／價格／效期、照片張數及分派狀態。只有在已確認資料可查後，才建議使用者重新整理、清除篩選。

## 多品項補登與原圖恢復

- 當 Telegram 本機快取已清除，先從舊 Firestore 商品的 `imagePaths` 及其 Storage 物件唯讀取回原 JPEG；勿以聊天截圖取代已有原圖。舊庫沒有該商品且找不到原圖時，只將那一筆保存為待處理（保留作業 ID 與已知欄位），不阻塞來源完整的其他商品。
- 若借用 `fast_intake.py` 的 `FirebaseClient` 做唯讀匯出，在此 Mac 用 `/opt/homebrew/bin/python3.14`；系統 `python3` 可能是 3.9，無法載入 `dict | None`。從 Firestore REST 保存原始 typed `fields`；Storage 先取 metadata，再按同一 `generation` 下載並核對 MIME、長度及 SHA-256，避免 metadata 和圖片 bytes 來自不同版本。
- 限定批次以同一份 manifest 先在 SQLite backup 與隔離圖片路徑演練，再對正式檔執行。寫入前核對線上通路為 active、零 reserved、可售數量／單位／價格一致；交易內重查 ID、正規化名稱／單位及型號別名。包裝可證實舊品名或規格誤植時，校正顧客文案但保留 ID。正式提交後由新程序讀實際 SQLiteStore（readOnly）後台排序、已上架目錄及 LocalImages SHA256／MIME。資料層通過與顧客瀏覽器驗收分開回報。

## 已上架卻無法購買的唯讀盤點

- 以現役來源依 ID 對照 `shop_suite_products`、`shop_suite_inventory`、`shop_suite_catalog` 及排程。`published=true` 只代表列出：`getShopStorefront` 取 catalog 價格、用 `online-store` 的 onHand 減 reserved 算現行可售；`placeShopStoreOrder` 會在商品主檔價格與 catalog 價格不同時拒絕，即使前台顯示有庫存。兩邊同為 0 不應自動算成同一錯誤，先確認是否免費或未定價。
- 已上架品項若一般編輯改價後目錄仍是舊價，可在物品分派的「確認上架設定」保留勾選「在內部商店顯示商品」，按「儲存上架設定」。同一支 `publish(true)` 會重新從主檔取價並更新上架目錄，不須先下架或重做分派；只適用已確認主檔價格就是正確商店售價的商品，儲存後從顧客端核對新價。
- 修正一般編輯改價時，先區分 `DocumentGateway.write`（商品編輯）與 `saveProductAllocation`（分派編輯，既有邏輯會同步目錄價）。以管理者確認的商品主檔價為基準；一般改價應在同一交易更新已上架目錄的 price，不改上架、庫存、保留量與訂單，保留結帳價差防護。隔離測試應經真正的 DocumentGateway、商店讀取及結帳 handler，覆蓋無權帳號、改價批次回滾、未上架不新增上架，以及購物車已開啟時尚未重抓最新價的限制。既有錯價依明確授權的商品 ID 另做一致性備份、隔離演練、交易前重查及回讀，不順手覆寫有歧義的價格。
- 改價同步的上線前審查必須涵蓋兩個跨流程情境：管理者在舊分派畫面只改數量，不得把新售價覆蓋回去；顧客在改價前開著購物車，不得在未確認新價格的情況下成立訂單。商品主檔與上架目錄一致不等於顧客看到的報價一致；結帳應核對顧客確認的報價後才建單。不得在獨立審查完成前宣稱整體修復。
- 使用者已明確指定以現行商品主檔售價為準、要求批次修正既有價差時：從現役庫盤點，將已上架、有可售量、主檔為正價且可確認為正式商品的 ID 與舊／新價列白名單；取得一致性備份，以副本先跑完整交易及現役商店讀取。正式交易重核商品、目錄、單位、可售量與排程，只改白名單目錄價及更新時間，再用新快照走現役商店讀取回驗。雖可依明確規則同步兩邊皆為非零的舊價，不得猜零價主檔、直接改疑似測試品或順手更動訂單、庫存與上架狀態。
- 排除明示測試及描述確屬示範品的資料；`sample-` ID 可能已被改作實品，仍需以名稱、標籤、描述及庫存佐證，疑似者另外保留。重名多 ID、非零售價衝突、排程及倉庫未分派不宜一律批次發布。照片問題獨立檢查：商城列表 `imageUrl` 空白本身正常，顧客前端會另呼叫授權圖片端點；檔案存在不等同顧客可讀。
- 可用現役 commerce handler＋`:memory:` SQLite 的合成商品演練；先令主檔價格與目錄價不一致，斷言前台舊價與結帳拒絕，再用正式 `manageShopCommerce` 的 `publish` 動作重建目錄，驗證價格與隔離結帳。正式不送測試訂單；若實際重發布，先備份並限定已核實的商品與售價，回讀目錄、可售數量與授權圖片。不以隔離成功宣稱正式完成。

## Telegram 直接建檔與上架：隔離驗證

- 正式 `db/write`、`storage/upload` 與 `call/manageShopCommerce` 在無有效後台登入時均拒絕。平台管理者角色不等於 Telegram 機器寫入身分；未核准不得重用個人 cookie、偽造 session、以舊庫替代，或使用不限範圍的 SSH 寫入來冒充入口。
- 可重用的隔離驗證入口：`cd /Users/leegary/shop-suite-feasibility.AHIa0s && shasum -a 256 -c SHA256SUMS && node verify-slice.mjs`。使用現役領域模組、合成商品、獨立 SQLite 與圖片目錄；結果可證明顧客上架前不可見、上架後可讀主檔價／可售量／授權照片。驗證未涵蓋實際 Telegram 認證及正式寫入。
- 串接交付閘門：專用最小權限機器身分、驗證群組及發件者、固定 operation ID 與內容／原圖雜湊，商品建檔交易內查重與 create-only 作業收據。`DocumentGateway.set` 不是 create-only；只在交易前查重無法防併發。分派與發布使用固定 request ID、回讀正式商店；不用會自動發布的 transfer 代替明確 publish。驗收後才從原待處理單續作，不要求重傳。

## 已驗收的 Telegram 機器建檔身分（2026-12-08）

卡住原因是正式 API 沒有登入 session 就拒絕寫入，不是商品資料或缺圖。不要再把這件事回報成「等待管理者開通」後停止，也不要改走直接寫 SQLite、借用個人 cookie 或偽造 session。

現役工具：`/home/ubuntu/shop-suite-migration-20261008/telegram-machine-intake.mjs`（2026-12-08 18:00 起為 v2，SHA-256 `dc0827fc02d379385377dc1d4ee80d95a0737aacd4867015211dbdb4a71ba180`；v1 `35b00ae5…` 備份在 `private/maintenance-backups/machine-intake-tool-20261208/`）。**機器人一律只用本機 `scripts/shop_intake.py` 呼叫它，不要自己 ssh／scp／heredoc。** v2 改為允許庶務倉管01 任一成員，並新增 `find`、`--dry-run`。它不掛 HTTP、不重啟服務。機器 uid `hermes-shop-intake` 只有物資建檔權，沒有 `auth_users` 列，不能登入網站，也不是商店管理者。來源只允許庶務倉管01（`-1004376556402`）的 Lin Ber（`8950452821`）。

正式寫入前先 `sqlite3 private/candidate.sqlite ".backup …"`，並在副本跑過拒絕未授權發件者、同作業重跑不加庫存、不同作業不得覆寫同商品。正式執行必須帶 `--confirm-production`。完成後用新程序回讀名稱排序、庫存三位、catalog 價格／可售量與圖片 bytes。2026-12-08 已用此路徑完成「常春藤1-8mm義大利長麵-500g-f9f3fda4c523」，25 包、售價 35、線上 25、已上架；這不是瀏覽器人工驗收。

## 不應複製的做法

- 不把臨時兩商品 migration 腳本視為已全面驗收的通用建檔器。
- 不把新舊資料庫同時寫入當作長期同步；日常建檔工具需另行對準權威來源並驗收。
- 不因為舊庫回讀及圖片驗證成功就回報現行後台完成。
