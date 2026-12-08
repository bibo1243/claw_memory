---
name: shop-suite-inventory-intake
description: "使用者在 Telegram 傳送商品／物資照片、數量或補貨資訊時，快速辨識並新增／更新慈馨進銷存工作台；支援同組多圖、裸數字數量、連續批次、圖片壓縮上傳、精確去重、Firebase 回讀驗證，以及線上商店／慈馨福利社的分派與自動上架。"
version: 2.4.0
author: Hermes Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [inventory, shop-suite, product-intake, OCR, Firebase, Telegram, batch]
    related_skills: [business-card-intake, ocr-and-documents, ams-portal-deployment]
---

# 慈馨進銷存照片快速建檔

## 正式建檔路徑（2026-12-08 起，唯一做法）

> **舊路徑已停用**：原 Firebase、`fast_intake.py` 與 `ego-browser` 建檔流程均已退役，一律不再使用。

當「庶務倉管01」（`chatId = -1004376556402`）任一成員傳送商品照片與資訊時，只透過本機腳本執行：
`/opt/homebrew/bin/python3.14 ~/.hermes/skills/productivity/shop-suite-inventory-intake/scripts/shop_intake.py`（以下簡寫 `shop_intake.py`；不要用系統 `python3`，它是 3.9）

### 標準步驟
1. **查重**：先執行 `shop_intake.py find <關鍵字>` 查詢正式庫是否已有同名商品。
   - 若查到同名／同品項既有商品，**禁止新建**，請回報既有商品資料並詢問是否為補貨（restock）。
2. **補齊必填欄位**：僅在缺少必要資訊時才追問（必填：`name` 品名、`unit` 單位、`quantity` 數量、`price` 售價；`expiryDate` 效期有就填，包裝上真的沒有可留空 `""` 並在回覆註明；其餘如分類、存放位置標籤、備註可依訊息填寫或留空）。
3. **保存照片**：將暫存（cache）照片複製到 `~/.hermes/shop-suite-pending/images/`，並計算原圖 SHA-256。
4. **寫入新版 manifest**：在 `~/.hermes/shop-suite-pending/` 建立 JSON 檔，採新版 schema：
   - `operationId` 固定為 `telegram:<chatId>:<userId>:image:<原圖sha256>`
   - `source` 含 `platform: "telegram"`、`chatId`、`chatName`、`userId`（數字字串）、`userName`
   - `product` 含 `name`、`unit`、`quantity`、`price`、`expiryDate`（`YYYY-MM-DD` 或 `""`）、`category`、`tags`、`description`、`allocateOnline`、`allocateWelfare`、`publishNow`
   - `originalImage` 含 `path`（pending 目錄內路徑）與 `sha256`
5. **執行建檔**：呼叫 `shop_intake.py create <manifest.json>`（必要時可先加 `--dry-run` 演練）。
6. **回覆結果**：解析腳本輸出的單行 JSON 摘要，回覆：
   - 品名、數量與單位、售價、效期、線上庫存（`online`）、上架狀態（`published`）、圖片驗證（`imageVerified`）、`productId`
   - 可點擊連結：[後台管理](https://106.55.18.124/shop-suite/admin)、[線上商店](https://106.55.18.124/shop-suite/)
   - 搜尋關鍵字（`searchKeyword`，方便直接貼上查詢）

### 預設值
- 庶務倉管01 的商品，沒特別說明時：`allocateOnline` = 全部數量、`allocateWelfare` = 0、`publishNow` = true（上架線上商店）。對方說「只入庫／不上架」時改為 0／false。
- 存放位置（例如「兒家C9.1-2 f 1-1」「少家B2」）放進 `tags`，並寫進 `description`「存放位置：…」。
- 一則訊息一筆商品；資料齊全就直接建，不要再做長時間的探索或讀程式碼，整個流程應在幾分鐘內完成。

### 嚴格規則
- **禁止自行執行 `ssh`、`scp`、heredoc 或 `python -c`**，所有遠端操作必須只透過 `shop_intake.py` 完成。
- **例行建檔不需讀取冗長參考文件**（references），直接依本節流程執行。
- **只新增、不修改既有商品**：此路徑不得用來編輯或覆寫已存在商品。
- **既有同名商品不建檔**：一律先回報現有品項並詢問是否為補貨。
- **失敗時保留現場**：若指令失敗，保留 `~/.hermes/shop-suite-pending/` 內的 manifest 與圖片（不刪除），直接回報精確錯誤訊息。

> 以下為舊版說明與歷史紀錄；與上面「正式建檔路徑」衝突時，一律以上面為準。

## 用途

使用者在 Telegram 傳送商品、物資、包裝、庫存標籤或手寫備註照片時，商品資訊足夠即視為建檔指令，不另問是否建檔。對使用者只有一個正式建檔流程：不要求區分內外系統或選資料庫；「線上庫存」是同一筆商品的庫存分派，不另建商品。只有必要商品資訊不明才詢問；遇技術阻塞先找已授權的正式替代路徑，仍無法寫入才回報未建檔並保留原單。正式後台：

`https://repair-website-20251213-v2.web.app/shop-suite/admin`

名片、聯絡人與公司資料改用 `business-card-intake`，不得混入商品集合。

## Lin Ber／庶務倉管01：Telegram 建檔後預設上架

收到 Lin Ber（Telegram user ID `8950452821`）在「庶務倉管01」的商品照與足夠資訊，即直接以正式平台建檔；未指定線上商店／福利社時，預設把本次可分派量放線上並儲存上架設定，不再詢問。明示通路、只入庫、不上架或延後日期優先；不跨群組／傳送者套用。此為作業規則，不代表正式 Telegram 寫入通道已部署，也不授權放寬權限。需回讀正式目錄與商品照後才回報上架完成。

## 現行權威來源與完成驗證（優先於下方舊 Firebase 流程）

**每次新增、修改、分派或處理「後台搜尋不到」時，先確認現行後台的真正讀寫來源。** Hosting 網址、SDK 檔名和舊工具成功訊息都不是資料來源證據。沿頁面 app → SDK／adapter → 實際 API 確認；只有在與現行後台相同的資料來源回讀，才能回報完成。未登入的 API 回應不代表查無商品。

2026-10-21 實測：線上 `shop-suite/app.js` 優先使用騰訊雲；`sdk/firebase-firestore.js` 是自建相容層，經 `sdk/shared.js` 呼叫同源 `/shop-suite/api/db/read`、`db/write`。舊 `fast_intake.py` 直接寫 Google Firestore，僅適用已確認仍以該 Firestore 為權威來源的站點，或舊資料唯讀匯出；不能用它的成功回應證明現行後台完成。下方所有固定腳本與 Firestore 完成閘門均受本節前提約束，不能據此繼續寫舊庫。

使用者要求把已建商品補到新系統時，預設保留商品 ID、價格、效期、位置、圖片及已授權分派，**不是再加一次庫存**。先於新來源依 ID 與正規化「名稱＋單位」查重；明確授權後按限定商品範圍補入，不需重傳原圖。既有分派、訂單 reserved 或同款資料有衝突時，不盲目覆寫。寫前一致性備份，交易內再次查重；商品、inventory、catalog 與 operation marker 一起提交。

完成後以新連線重現正式後台查詢，核對商品與分派／上架資料，並用新系統的圖片讀取層驗證實際 bytes、MIME 與來源 hash。若只做後端驗證，不宣稱已人工驗證 UI。回覆附後台連結及可搜尋關鍵字，不能把「重新整理／清除篩選」當成未修資料的替代方案。

診斷與安全補入流程、當次現役服務線索及驗證細節：`references/active-backend-migration.md`。此為已驗證的限定資料修復方式，不代表通用新系統建檔器已完成驗收；不得將臨時 migration 腳本冒充日常工具。

## 已授權參特批次延後上架

Lin Ber 在 Telegram「庶務倉管02」的本批「［參特］」商品，預設提前建檔但不得立即公開，統一於 **2026-10-30 00:00 Asia/Taipei** 上架。現役伺服器已有持久 systemd timer 與限定新建工具；後續同批商品須加入 `scheduled_shop_releases`，不得走會立即上架的舊分派路徑。操作範圍、固定命令、hash、驗證與限制見 `references/scheduled-sante-release.md`；不跨群組／傳送者套用，也不將限定工具誤稱為通用新後台建檔器。

## 延後上架的授權與維護閘門

- **排程時間不是授權來源。** publish 必須獨立遵守已授權批次的最早公開時間，並在預檢與寫入交易內重查排程列時間吻合；不能只相信可變的 `due_at` 或 timer。改早、改晚或授權不一致均 fail-closed。
- **授權指紋要在發布前實際重驗。** 保存獨立於可變商品文件的每個 operation 授權 payload（商品關鍵欄位、數量、原圖內容 hash、授權時間），發布時重算 fingerprint 與持久記錄比對，再核對商品身份、單位、價格、庫存及圖片引用／bytes。只保存 fingerprint、只驗圖片、或只驗庫存守恆都不足；漂移時拒絕且保留現場，不自行覆寫商品或重建授權。不同商品從各自 manifest 取得授權值，不能硬編碼第一筆商品的價格／數量。
- **最小安全修復流程。** 先備份現役腳本與一致性 DB 副本，按 TDD 重現阻擋漏洞；在隔離副本測未到期、精確到期、due_at 竄改、商品／catalog 漂移、授權缺失／指紋不符、整批回滾與同批不同商品。每個負向案例從獨立未發布基線開始，避免前一案例已發布使後續只因 no-op 而假通過。人工時間只注入隔離副本，正式 CLI 不開假時間入口；維持既有 timer/service，除非修復確需變更。
- **正式零變更驗收與交付。** 不以提前公開真品測成功路徑。用唯讀連線及正式 adapter 查後台可見、公開 `published=true` query 不含目標，核對 pending／due_at／published_at；必要時比較 schema、documents、排程列的前後邏輯 hash。交付精確 unified diff、紅綠測試原始輸出、部署 hash、未公開回讀及 timer 下次觸發時間；自測通過不等於新版獨立審查完成。

批次目前的 payload 儲存位置、已驗證 hash、回歸測試與證據入口見 `references/scheduled-sante-release.md`。

## 日常建檔與程式維護的邊界

- **一般建檔是執行既有工具。** 資料清楚後，保存 manifest 與固定 operation ID → 執行固定腳本 → 回讀商品、圖片及本次指定欄位 → 回報結果。必要時先做一次唯讀 preflight；通過後直接執行，不為一般建檔載入 TDD、除錯或技能撰寫流程。
- **完整品質閘門是版本驗收，不是每筆商品的前置工作。** 未修改程式、沒有實際錯誤且目前版本已有可核對的驗收證據時，不重新讀整份原始碼、跑全套測試或派獨立審查。商品／圖片／分派的寫後回讀仍每筆必做。
- **舊的「尚未驗證」註記先查版本證據。** 查 `references/release-validation.json`（若存在）的腳本 SHA-256、驗收時間、測試及審查結果；雜湊不符或沒有紀錄，代表驗收狀態未知，不能假裝已通過。歷史日期註記不應永久觸發每筆重新驗收。
- **發現程式阻塞時，立即明說。** 保留 pending manifest、原圖、operation ID，回報「尚未建檔，卡在：具體錯誤」。日常建檔不得自行擴大為全面重構、補測所有邊界或持續改 skill。確有必修問題時交給獨立維護工作，以最小修正及版本品質閘門驗證；不可繞過已知安全缺陷來求快。
- **維護結果必須回到原商品。** 修正及必要驗收完成後，沿用原 manifest 與 operation ID 續做；不要求同一 Telegram session 持續運行等待。不得用「技能已改善」代替商品完成。若另一程序仍在處理同一 pending，不另開競爭寫入。
- **日常建檔不得變成程式維護。** 若腳本雜湊不符、驗收未完成或獨立審查仍在進行，先保存 pending manifest、原圖與 operation ID，立即向使用者說明「尚未建檔，等待版本驗收」，並結束本次建檔工作；不得在此商品 session 編輯腳本／測試、反覆跑全套測試或派出審查。由獨立維護工作完成驗收後，再依 pending 清單逐項執行唯讀預檢、正式寫入與回讀；不能把等待審查或草稿當成建檔成功。若已知阻擋性缺陷，維護完成前不得遠端寫入。
- **進度要說明實際階段。** 超過兩分鐘仍未完成時，說明停在辨識、授權、寫入、回讀或程式修復哪一步及是否已寫入。尚有程式修正／驗收時不得說「最後一步」或「馬上完成」。避免把逐條工具命令當作使用者需要的進度。

## 核心原則

**對外上架回報：** 只有從正式商店的同一資料來源確認商品進入已上架目錄、可售量與價格正確、商品照可讀，才能回報「已上架」。驗證缺一項時，明說哪一項尚未確認，不能以舊庫、建檔成功、預覽或排程替代。回覆前核對引用訊息與正文是同一商品（尤其是同批相近品名）。

1. **照片即建檔指令。** 不只描述圖片；商品身份、單位與數量清楚後立即寫入。
2. **照片必須綁定上傳。** 只要本次事件有收到圖片，manifest 的 `images` 必須至少包含該圖片的絕對路徑；不得以空陣列建檔或更新，也不得在 `imagesVerified` 為空時回報照片建檔完成。正式寫入前檢查圖片存在，寫入後必須逐張回讀 Storage 的路徑、大小與 MIME type；任何圖片未驗證都只能回報失敗／待處理，不得宣稱完成。
2. **同一媒體訊息包＝同一物品。** 同組多圖可能是正面、背面、底部、配件或標籤，不因外觀差異自行拆成多項。
3. **裸數字＝同一群組、同一傳送者最近一組商品的數量。** 同包或緊接照片輸入的「3」只綁定到該傳送者最近一組尚未確定數量的照片；不得綁到其他使用者或其他群組。
4. **單位由物品類型決定。** 電器＝台、卡片＝張、瓶裝＝瓶、盒裝＝盒、袋裝＝包／袋、一般小物＝個；只有庫存意義可能重大錯誤時才詢問。
5. **連續批次不中斷。** 使用者可在上一項處理期間繼續傳送；每組照片建立獨立草稿並依序處理。
6. **澄清後直接續接。** 使用者補充商品名稱、身份、單位或數量後，使用原照片立即建檔；不得要求重傳，也不得等第二次「請建檔」。
7. **回讀後才算完成。** 草稿、技能更新、上傳嘗試或 HTTP 200 都不等於完成；必須回讀 Firestore 與圖片。
8. **每個來源事件先固定 operation ID。** 在任何圖片上傳或 Firestore 寫入前，將 Telegram 的 `chat_id + user_id + media_group_id/message_id` 固定為該 pending item 的 `operationId`；同一事件重試沿用、不同補貨事件不可重用。若平台 ID 無法取得，先產生 UUID 並持久化到 manifest／草稿，再執行副作用。正式非 dry-run／preflight 寫入若未明確提供穩定 `operationId`，腳本必須在取得 token 或使用網路前拒絕。
9. **回覆／引用關係優先於時間鄰近。** 使用者回覆某張照片補上「300元 2瓶」時，只更新該被引用照片所屬的 pending item；同一批出現兩款外觀相近商品時，不得把數量或價格依訊息先後順序猜配。
10. **明確詢價問題不是建檔指令。** 「詢價來源處／哪裡可以詢價／供應商是誰」代表要找吊牌或包裝上的委製商、代理商、電話與貨號，不得自動新增庫存，也不得誤解成詢問先前價格的資料來源。OCR 若對電話或廠商名稱產生衝突，應說明無法可靠確認並要求補拍吊牌下方近照，不可挑一個結果猜測。
11. **分派意圖要明確。** 「分配在線上商店」「放到福利社」「上架線上」「分 X 到線上」等語句是分派（allocation）指令，不是裝飾性備註。分派寫在獨立集合（`shop_suite_inventory`），只建商品不等於已分派；帶分派意圖時，同一個 `fast_intake.py` 呼叫必須加 `--allocate-online`／`--allocate-welfare`（或 manifest 的 `allocateOnline`／`allocateWelfare`），由腳本在同一 commit 完成商品＋分派＋上架投影，不得事後要求使用者到管理頁手動補分派。**未寫通路或使用者說明「一般庫存」時，預設只建一般庫存、不分派、不上架。** 分派規格、欄位與守恆規則：讀取 `references/allocation-model.md`。

## 高速辨識順序

依下列順序走最短路徑，不重複分析：

1. **先用 Telegram 已提供的圖片描述。** 若已足以確認商品身份與必要資訊，不再呼叫 `vision_analyze`。
2. **只在必要時補看原圖。** 商品身份、型號、日期或標示不清楚時才用 `vision_analyze`。
3. **文字優先本機 OCR。** 包裝文字、到期日、價格、型號可用 macOS Vision（`zh-Hant`＋`en-US`）；小字先裁切、放大再辨識。固定腳本：`scripts/ocr_vision.py`（`vision_analyze` 額度 429 時的本機備援，輸出已按閱讀順序排序）。外部視覺服務失敗時不得虛構結果。
4. **直接建立精簡草稿。** 必填只有商品名稱、自然單位與數量；可確定的日期、價格、分類、標籤、體積與顧客備註再加入。
5. **只問一個集中問題。** 只有商品名稱、身份、數量或新增／補貨／盤點意義不清楚時才詢問；可處理的其他批次項目繼續執行。
6. **使用固定腳本。** 不要每次臨時重寫 Firestore／Storage 程式；直接呼叫 `scripts/fast_intake.py`。

## 訊息分組與多人佇列

Hermes Telegram 普通群組的預設 session key 會包含 `chat_id` 與 `user_id`，相簿批次鍵還會加入 `media_group_id`。因此依下列層級隔離：

1. **不同群組：** 以 `chat_id` 分開；同一人在 A、B 群的待處理商品不得互相綁定。
2. **同群不同人：** 普通群組預設 `group_sessions_per_user=true`，以 `user_id` 分開；甲的裸數字不得套到乙的照片。
3. **同人不同相簿：** 每個 `media_group_id` 建立獨立 `pending item`；同組全部圖片保存在該草稿的 `images`。
4. **同人同群連續多項：** 裸數字只綁最近一個尚未有數量的草稿；若要補較早商品，應回覆該商品訊息或明寫商品名稱，不跨草稿猜測。
5. **Telegram 論壇 topic：** Hermes 預設 `thread_sessions_per_user=false`，同一 topic 內多人共用 session。多人同時建檔時，優先使用不同普通群組；若一定要用 topic，必須先明確啟用 per-user thread isolation 並評估其他 Telegram topic 的協作影響。

其他佇列規則：

- 同包 caption 與緊接訊息是該商品的權威上下文。
- 最近收到的裸數字只能在目前 session lane 內綁定；完成綁定後封存草稿。
- 新媒體群組開始新的商品草稿，不與上一組合併。
- 某項待確認時只暫停該項，不阻塞同一 lane 或其他 lane 的清楚項目。
- 使用者輸入「完成」時，只彙總該群組、該傳送者本批成功、待確認與失敗項目。
- 不使用跨使用者的「抵達時間最近」作為歸屬依據。

### 多群組建議

- 多人高頻上傳時，可依部門、據點或倉別建立多個**普通群組**；同一份 skill 不需複製，所有群組共用此版本。
- 每位可建檔的人必須在 Telegram allowlist；不要為方便而改成 `*` 全開。
- 群組分流只能隔離對話，所有群組仍共用同一 Firebase 商品集合；跨群組重複新增與同時補貨必須由下方 Firestore 競態保護處理。

## 追補訊息、包裝比例與同品照片

1. **結構化數量可先於照片到達。** 像「10包/6捲」、「20袋/5包」這類訊息若明顯是在描述下一項商品，先保留為目前 session lane 的 pending packaging context；下一組照片到達後直接套用，不要誤改上一項商品，也不要要求使用者重述。
2. **斜線比例的左側是庫存單位，右側是內包裝。** 「10包/6捲」預設解讀為庫存 `quantity=10`、`unit=包`，備註寫「每包6捲」；「20袋/5包」則為 `quantity=20`、`unit=袋`，備註寫「每袋5包」。除非照片或文字明確表示盤點總量，否則不要展開成 60 捲或 100 包。
3. **圖片標示與使用者文字衝突時，以商品分組為先。** 若上一項是抽取式衛生紙、後續文字卻說「捲」，不要立刻覆寫上一項；先判斷是否為下一項商品的預告，待下一張照片驗證。新照片一旦吻合，就直接建成新商品。
4. **明顯為已建商品的補充角度時，只補圖片。** 品牌、品名、規格、顏色均吻合，且沒有「補貨／新增／又有」語意時，以 `action=update + stockMode=replace` 保持目前庫存並附加圖片，不增加庫存。
5. **不要用「是」回答互斥選項。** 若必須詢問 A／B，問題應要求使用者直接回覆「補圖片」或「加庫存」等可辨識詞；收到單獨「是」時，優先結合 Telegram reply target 與後續媒體判斷，仍無法唯一判斷才追問一次。
6. **位置沒有獨立欄位時可保留。** 將「少家B2／少家R2」等位置寫入自然描述並加入同名標籤，不自行新增未定義的 Firestore 欄位。
7. **查價失敗不得把猜測包裝成查價結果。** 若找不到可核實的同款或相近款頁面，清楚標示「暫估」，並優先使用價格 `0` 等待補價；只有使用者明確允許估價時才寫入估算值，同時提供可驗證的搜尋／商品網址。不得因搜尋工具暫時無結果就捏造成交價。

## 分派：線上商店與慈馨福利社（v2.4 新增）

商品可以同時分派到銷售通路。使用者訊息出現「分配／分派到線上商店／線上賣／福利社」等語意時，建檔或更新必須附帶分派，不得只建庫存不分派：

- CLI：`--allocate-online N`、`--allocate-welfare N`；manifest：`"allocateOnline": N`、`"allocateWelfare": N`（兩者可並用；只給其一時另一邊為 0）。
- 分派寫入 `shop_suite_inventory/{productId}` 的 `balances`：`online-store`、`cixin-welfare`、`warehouse-main` 三位，`warehouse-main` 自動承接剩餘數量。
- 商品＋分派＋上架投影（`shop_suite_catalog`）＋operation marker 在同一個 Firestore commit 原子提交；線上數量 > 0 時自動上架（published、price、available）。
- 鐵律與管理頁一致：分派總量不得超過商品 `stock`（總量守恆）；各位置 `reserved`（訂單保留量）不可調低；其他自訂倉庫數量保持不動。
- 未說明福利社數量時，預設全部放線上商店（`--allocate-online <全部數量>`），並在回報中說明分派結果。
- 回報格式在原本欄位外加上：線上／福利社／倉庫各多少、是否已上架。

## 商品文案規則

`description` 是給顧客看的商品介紹，不是 OCR 或工作紀錄：

- 使用簡短、自然、直接的繁體中文。
- 保留顧客有用的用途、規格、尺寸、容量、顏色、型號、相容性、保存方式、限制與價格。
- 保留照片或 caption 中會影響使用／購買的備註。
- 不寫「圖片辨識：」、OCR 過程、信心分數、未填欄位、內部條碼、來源網站、進口商電話地址、回收／法規套話。
- 未知價格使用站台相容數字 `0`，但不要在商品文案中寫「價格未提供」。

## 新增、補貨與盤點判斷

先以正規化後的「商品名稱＋單位」比對既有商品：

- **查無相符商品：** `action=create`。
- **完全相符且使用者說補貨／新增／又有：** `action=update`、`stockMode=add`。
- **完全相符且使用者說目前共有／盤點後為：** `action=update`、`stockMode=replace`。
- **兩個以上可能相符，或不知道數量是新增量還是盤點總量：** 只問一次，不得猜測覆寫。
- **新增遇到同名同單位：** 腳本必須拒絕，不能建立重複資料。
- **更新：** 優先使用確定的 `productId`；`productId` 命中後，正規化名稱與單位也必須與現有商品一致，避免補貨時意外改寫商品身份；未指定欄位與舊圖片全部保留。
- **建立後補登價格／有效日期：** 使用者回覆成功訊息補充單一欄位時，直接沿用該訊息中的 `productId` 做 update，不要求重傳照片，也不建立同名新品。這類操作不得改變庫存；若現行腳本仍要求 `quantity`／`stockMode`，必須先即時回讀該商品的最新庫存再組 manifest，禁止沿用聊天中可能已過期的舊數量。更新完成後回讀目標欄位與庫存，確認價格／日期已寫入且庫存未變。
- **日期語意：** 罐底清楚標示 `EXP`／有效日期時可直接登錄；若只有製造日期與保存期限，可計算候選到期日，但商品標示語意不清、日期可能是批號或製造碼時不得猜測，應集中詢問或保留日期空白。

### 同款補圖、包裝換算與簡短回覆

- 使用者緊接既有商品傳送背面、成分或規格照片時，先判斷為「同款補圖」候選；若沒有「又有／補貨／新增」等庫存語意，不得自行增加庫存。
- 需要澄清時，不要提出可用「是／不是」回答的雙選問題（例如「是補圖還是新增庫存？」），因為使用者只回「是」時無法判定指向。改問可直接填語意的單一問題，例如「請回覆：補圖片／增加庫存」，或使用可點選選項。
- 「8包／袋」「每串6包」是包裝換算，不等於新增數量。庫存單位以使用者明說為準（如 30 串）；換算資訊寫入顧客備註。
- 若補圖必須透過 `stockMode=replace` 才能保存圖片，quantity 必須使用已回讀的目前庫存，完成後再次驗證庫存未變；不得把包裝內含數誤當成新庫存。
- 使用者只補充尺寸、成分、顏色、容量等備註時，直接續接最近的 pending item，不要求重傳照片。

### 價格、位置與無完全同款比價

- 線上 schema 沒有獨立位置欄位時，把「存放位置：少家B2／R2」寫入 `description`，並可加同名 tag，確保管理頁可搜尋。
- 使用者要求網路比價時，只引用實際核實的商品頁與標價，並標示「完全同款／相近款」。搜尋結果頁可作為後續查找入口，但不能當成已核實成交價。
- 找不到完全同款時，不可在未說明依據、未取得同意的情況下替使用者寫入臆測價格。可先以站台相容值 `0` 建檔並回報「價格待訂」，或先請使用者在列出的搜尋入口／相近款中決定；若使用者明確允許估價，才可寫入暫定價並標示為估價。

## 固定快速腳本

腳本：

```text
~/.hermes/skills/productivity/shop-suite-inventory-intake/scripts/fast_intake.py
```

### 單筆新增

```bash
/opt/homebrew/bin/python3.14 \
  ~/.hermes/skills/productivity/shop-suite-inventory-intake/scripts/fast_intake.py \
  --name '復古電風扇' --quantity 3 --unit '台' \
  --operation-id 'telegram:CHAT:USER:media:ALBUM' \
  --description '復古風格桌上型電風扇。' \
  --image '/absolute/path/bottom.jpg' \
  --image '/absolute/path/front.jpg'
```

### 批次建檔

先用 `write_file` 產生 `/tmp/shop-suite-batch.json`，再執行：

```bash
/opt/homebrew/bin/python3.14 \
  ~/.hermes/skills/productivity/shop-suite-inventory-intake/scripts/fast_intake.py \
  --manifest /tmp/shop-suite-batch.json
```

### 安全驗證

```bash
# 本機驗證，不使用網路
.../fast_intake.py --dry-run <其他參數>

# 只查授權、既有商品與重複情形，不寫入
.../fast_intake.py --preflight <其他參數>

# 回讀既有商品及全部圖片
.../fast_intake.py --verify-product-id '商品-ID'
```

詳細參數、更新模式、manifest 格式與回傳碼：讀取 `references/fast-path.md`。

分派（線上商店／慈馨福利社）資料結構、寫入規則與實作狀態：讀取 `references/allocation-model.md`。

Firestore uncertain commit、operation marker、Storage 恢復與清理決策：讀取 `references/idempotent-firebase-writes.md`；REST commit 的 write 形狀、回應分支與測試 mock 慣例：讀取 `references/firebase-rest-commit-details.md`。

## 腳本保證

- 一次取得 access token，整批只掃描一次商品集合。
- 所有欄位與本機圖片檢查在遠端副作用前完成。
- 名稱與單位做 NFKC、大小寫與空白正規化後精確去重。
- 新增商品 ID 由「正規化名稱＋單位」確定性產生，並帶 `currentDocument.exists=false`；不同群組同時新增相同商品時只能有一筆成功，建立時自訂不相符的 ID 會被拒絕。
- 圖片預設以 `sips` 壓至長邊 1600px、JPEG 76%，最多四張並行上傳；object path 只由 `operationId`、圖片序號與原始內容雜湊確定產生，不得依賴本機檔名或副檔名。
- 商品文件與 `operations/{sha256(operationId)}` marker 必須用 Firestore `documents:commit` 原子提交；mutation 不得使用通用 HTTP 盲重試。
- create 使用 `currentDocument.exists=false`；update 使用 `currentDocument.updateTime`。真正的 updateTime 競態才重新讀取最新庫存並有界重算一次。
- commit 回應遺失時先查 operation marker：存在即視為成功；marker 也無法確認時保留新圖片與 operation ID，不得重送補貨或清圖。圖片上傳後、atomic commit 前的第二次 marker 查詢若失敗，也必須視為 uncertain 並禁止清圖，因另一程序可能已提交並引用相同確定性路徑。
- 再次執行同一 operation 時，必須在任何 Storage 副作用前查 marker；已存在則直接回讀，不再上傳或計算 `stockMode=add`。
- Storage upload 使用 `ifGenerationMatch=0`，避免同一確定性路徑被並行覆寫；response 遺失時先查 object metadata。所有清理保留 upload generation 並以 `ifGenerationMatch` 刪除。
- 所有圖片清理逐張 best-effort；單張刪除失敗只附加到該筆錯誤，不得中止其餘圖片或後續商品。
- 寫入後回讀名稱、單位、庫存及每張圖片的 size／content type。
- manifest 必須逐筆驗證；單筆非法欄位或圖片只隔離自身，不得讓整批在第一筆錯誤時中止。
- 批次單筆失敗不阻塞其他可安全處理的項目。

## 快速腳本變更品質閘門

每次修改 `scripts/fast_intake.py`、測試、Firestore／Storage 寫入、庫存計算或失敗清理後，必須重新跑完整品質閘門；先前通過的結果不能套用到後續版本。若工具次數或時間用盡而無法重跑，只能標示「已修改、尚未驗證」，不得宣稱正式可用。

完整測試矩陣、乾跑、唯讀預檢、線上回讀、獨立審查及 `AGENTS.md` 分層原則：讀取 `references/verification-gates.md`。

## 權限與安全

- 目標集合固定為 `artifacts/default-app-id/public/data/shop_suite_products`；不得誤用根層集合。
- 使用本機已授權、對專案具權限的 `gcloud` 帳號；管理頁 owner 帳號為 `bibo1243@gmail.com`。
- 不向使用者索取密碼、OTP、cookie、API key、token 或 service-account private key。
- 不為建檔降低 owner gate、修改 Firebase rules 或權限。
- 不建立測試／假商品測權限；使用 `--preflight` 做唯讀驗證。
- 自動流程不執行刪除、批次 taxonomy 變更、權限修改或不明確覆寫。
- 原始照片保留至圖片與 Firestore 回讀完成。

完整資料欄位與 Storage 慣例：讀取 `references/live-schema.md`。

## 中斷與恢復

- **重複傳送不代表再次補貨。** 若使用者在中斷後重述同一價格、分派或商品指令，先找到原 pending manifest，沿用原 operation ID；不能因多收到一則訊息就新增庫存或建立第二個寫入事件。若尚未寫入則續做；若已提交則走 marker／回讀驗證，不重算補貨。
- **已寫入但回覆中斷時，補完驗證再回報。** 保留正式執行取得的 productId，先執行 `--verify-product-id` 並補讀本次指定欄位；若使用者已接著傳新商品，原商品與新商品仍是兩個獨立事件，可在新商品完成回報中簡短補充前項狀態。不能把「Operation interrupted」當成寫入未發生，也不能只看 completed 就跳過回讀。
- **多款追補指令依已確認的商品 ID 批次處理。** 「洗衣網兩款$70」表示兩款各自每個售價70，不是兩款合售70；「皆於線上商店販售」表示把被指涉商品各自目前可分派的總庫存放到線上，不是建立新品。先即時回讀每款，再建立獨立 operation ID 的 batch manifest；價格更新保持庫存與圖片，分派更新保留價格且由 preflight 檢查 reserved／其他倉庫。指涉範圍不唯一時才詢問。
- **分派意圖不跨商品默默繼承。** 前一商品說全數線上，不代表下一張照片也要線上。新事件未提銷售通路時僅建檔，完成回報可簡短標明尚未分派；後續明確補充「於線上商店」時再更新該商品。
- 上傳、寫入或驗證逾時／中斷時，該商品維持 pending。
- 先重新查詢是否已有相符文件，避免重複建立。
- 未寫入則重試；已寫入但驗證不明則用 `--verify-product-id` 回讀。
- 不要求使用者重傳照片或重述需求。
- 只有取得實際 `productId` 並完成商品與圖片驗證後才能回報成功。

## 關鍵欄位的補充回讀

`--verify-product-id` 主要回報身份、庫存、分派、上架狀態與圖片驗證，未必列出 `expiryDate`、`description` 等所有商品欄位。若本次輸入包含到期日、位置、規格或其他會影響管理的欄位，完成後除了執行 `--verify-product-id`，還要用 `fast_intake.py` 的唯讀 `FirebaseClient.get_product()`／`get_document()` 回讀並確認這些指定欄位；不得只因商品、庫存與圖片驗證成功，就推定附加欄位已寫入。補充回讀只可讀取，不得直接改寫資料。

## 首次正式分派的版本驗證紀錄

當 `references/release-validation.json` 的腳本與測試 SHA-256 均與目前檔案相符，且測試、dry-run、preflight 已有通過紀錄時，首次正式分派可作為線上冒煙寫入：先保存這些既有通過證據，再執行單筆正式任務並完整回讀商品、分派、catalog 與圖片；成功後將該筆結果寫回 `release-validation.json` 的 `readback` 與 `liveWriteVerified`。不得把腳本雜湊不符或缺少驗收紀錄視作已驗收，也不得把 `liveWriteVerified=true` 誤標為獨立程式碼審查已通過；審查仍未完成時，明確保留 `independentReview.status=pending` 及相應的部分驗收狀態。

實務順序：先固定並持久化 operation ID 的 pending manifest → 無網路 dry-run → Firebase 唯讀 preflight（核對去重與 allocation 投影）→ 正式寫入 → `--verify-product-id` → 補讀本次新增的價格、描述／位置、標籤及 catalog 指定欄位 → 更新驗收紀錄。若工具不能取得 Telegram 來源識別碼，使用持久化 UUID，不能只用每次執行時臨時產生的 ID。

## 完成回報

**硬性閘門：不得用「已記錄」或「已建檔」代替實際後台寫入。** 必須取得現行權威來源的 productId、商品回讀及圖片驗證，才能宣稱已建檔。僅在確認後台仍使用舊 Firestore 時，才以 `fast_intake.py` 的 `completed` 與 `--verify-product-id` 作為該來源的驗證；騰訊新系統必須改用其正式資料層驗證，不能以舊庫回讀抵充。兩個 Hosting 網址是否使用同一資料庫應即時查 adapter，禁止僅憑歷史認定。若前一次未取得現行後台完成證據，下次續作先查現行來源再執行限定新增／更新，不假設存在，也不因重試重複加庫存。

**分派閘門：** 使用者訊息含分派意圖時，回報完成前必須確認回讀結果含分派欄位（`allocation.online`／`allocation.welfare` 與 `published`）；回讀沒有分派資料就等於分派未完成，不得宣稱「已分配」。既有商品補分派時先回讀現況（既有 reserved、其他自訂倉庫）再決定數量，數量不明時集中問一次。

**商品網址同步閘門：** 每筆新增或更新在完成 Firestore、分派（若有）與圖片回讀後，**必須在同一則完成回報中主動附上可點擊的商品存取網址**；不等待使用者再次要求，也不得只給商品 ID。現行已驗證且可支援商品定位的連結為「倉管後台網址」：`https://repair-website-20251213-v2.web.app/shop-suite/admin`，並需同時列出商品 ID，方便在後台搜尋定位。除非使用者另外要求公開商店網址，否則不得用公開商店目錄取代倉管後台網址。現行倉管後台沒有已驗證的單品 deep-link，禁止自行拼接未受前台支援的 `?productId=` 或 `#productId`。若未來取得並驗證公開商店的單品網址，必須另以「公開商店網址」標示，不得與倉管後台網址混稱。任何缺少可點擊網址的完成回報都視為未完成。

每筆成功只需回報：

- 新增或更新
- 商品名稱
- 數量與單位
- 剩餘量
- 商品 ID
- 商品網址（倉管後台）
- 已驗證的圖片張數

不要回報冗長 OCR 過程或內部 REST 細節。

## 完成條件

- [ ] 商品身份、單位與數量已確定。
- [ ] 已比對既有商品並選定新增／補貨／盤點模式。
- [ ] 使用者有分派意圖時：分派已寫入並回讀（inventory 三位數量與 `published` 正確），數量不明者已集中詢問。
- [ ] Firestore 文件可回讀，名稱、單位與庫存正確。
- [ ] 每張新圖片的 Storage object 存在且大小大於 0。
- [ ] 失敗項目保留草稿，其他清楚項目未被阻塞。
- [ ] 回覆含操作類型、商品名稱、數量、單位、ID、商品網址與圖片驗證數（有分派時加線上／福利社數量）。
