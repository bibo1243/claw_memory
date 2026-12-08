# 2026-10-30 參特批次：現行 SQLite 提前建檔與定時上架

## 僅限已授權範圍

Lin Ber 在 Telegram「庶務倉管02」的本批標記「［參特］」商品，一律 `2026-10-30T00:00:00+08:00`（Asia/Taipei）延後上架。不得跨其他人／群組或批次套用。政策亦保存於 `~/.hermes/shop-suite-pending/sante-20261030-policy.json`。標記不是可公開指令；必須保持 catalog.published=false，並加入同一持久排程。

## 已驗證實作（2026-10-23）

- 現役服務 `shop-suite-production`；使用前仍須 `systemctl show ... -p WorkingDirectory -p ExecStart`、health 重查。
- 伺服器 `/home/ubuntu/shop-suite-migration-20261008/scheduled_release.py`。
- 正式 DB `private/candidate.sqlite`，圖片 `private/objects`，排程表 `scheduled_shop_releases`，批次 `sante-20261030`。
- 固定排程 `shop-suite-sante-20261030.timer` → 同名 `.service`；`OnCalendar=2026-10-30 00:00:00 Asia/Taipei`、Persistent=true，失敗每60秒重試；UTC為2026-10-29 16:00:00。
- 2026-10-23 阻擋修正版腳本 SHA256 `59f8a1619d13c83a39a2db8d31f8cac75765d50cfbbc808d94a34817a214d415`；測試 SHA256 `4627538ac725c89776c21b16cf00e9ded8f3907263cbd5c34d574d773c001ec1`。先前 `ad38593b33f8ff268166e2dccc3d36ad3e69ae150f379d4a80984e159787c233` 雖通過9項測試，仍有 due_at 可改早與商品漂移照常上架的阻擋缺陷，不可當成安全驗收版本。
- 阻擋修正版已部署，16項自測與正式資料隔離副本驗證通過；修正版的新一輪獨立審查未在該 session 完成，不得混稱已獨立審查通過。每次使用仍核對現役 hash，不把歷史驗證當永久證明。
- 本機本次證據 `~/.hermes/shop-suite-pending/scheduled-release-fix/evidence/`；舊工作副本 `~/.hermes/shop-suite-pending/scheduled-release-work/` 僅作歷史參考。

## 後續同批新品加入流程

1. 固定 operationId，保留原圖與 pending manifest；重查來源、腳本 hash、timer、同名同單位與目標 ID。
2. 此工具**僅驗證單張 JPEG、新建商品／原 operation 冪等重試**，不是既有商品補貨／更新通用工具；多圖、非JPEG、同款既有商品先停下處理，不得繞過去重。新 operation 使用自己的 manifest，不能重用泡麵事件。
3. 將原圖與 manifest 放伺服器 private 目錄，圖片絕對路徑改為伺服器檔案；requestedPublishAt 必須原字串 `2026-10-30T00:00:00+08:00`，商品名稱包含前置參特標記。
4. 執行 `python3 /home/ubuntu/shop-suite-migration-20261008/scheduled_release.py intake --db /home/ubuntu/shop-suite-migration-20261008/private/candidate.sqlite --objects /home/ubuntu/shop-suite-migration-20261008/private/objects --backups /home/ubuntu/shop-suite-migration-20261008/private/backups/sante-20261030 --manifest <伺服器manifest絕對路徑>`。
5. 工具先 SQLite backup，再 BEGIN IMMEDIATE 鎖內查重，原子新增 product、inventory（online-store數量）、catalog（published=false）、operation marker 與排程記錄。圖片以內容hash穩定路徑保存；不增加第二次庫存。相同 operation payload 改變會拒絕。
6. 新連線以正式 SQLiteStore `orderBy('name')` 確認後台可查，published=true catalog query 不含新商品；LocalImages 下載核對 bytes/hash/MIME。核對排程 status=pending、due_at 正確，timer enabled/active。**不得因線上庫存已分派就宣稱已公開。**
7. 上架測試只在 SQLite backup 副本注入時間；生產 CLI 不接受假時間。只有確認真實時間仍早於授權 DUE 時，正式執行才應輸出 `{"published":[]}`；到期後執行會真的發布，不得把歷史「現在不發布」當永久安全命令。不可用真品提前上架測試。
8. 回覆後台網址、productId、價格、庫存、照片驗證及指定台北上架時間；如尚未到期，明說已建檔但尚未公開，不宣稱已執行未來上架。

## 驗證與陷阱

- `python3 -m unittest -v test_scheduled_release`：阻擋修正版16項通過；原9項保留，另驗 due_at 改早／改晚、商品關鍵欄位漂移、catalog 漂移、授權檔缺失／內容竄改、排程 fingerprint 漂移、同批獨立授權與第二商品漂移整批回滾。負向矩陣應逐案重置未發布基線。
- publish 預檢與 `BEGIN IMMEDIATE` 交易內都要求 `due_at == DUE`，且真實／測試時鐘不得早於 DUE；不一致報 `authorized due mismatch`。不能用改動 DB due_at 模擬合法提早發布。
- intake 保存原 manifest 的商品 payload（不含圖片本機路徑）、原圖 SHA256 與 due，位置 `private/objects/.scheduled-authorizations/sante-20261030/<sha256(operationId)>.json`，權限0600；既有不同 payload 拒絕覆寫。publish 從此讀回，重算 canonical JSON fingerprint 與排程列比對，並驗 product 身份、名稱、單位、價格、stock／initialStock／reducedStock、品牌、說明與全部圖片引用；catalog price／unit／available／imageUrl 也須吻合。原圖 bytes／SHA256 與既有庫存／reserved 檢查仍保留。
- 既有 pending 若缺授權檔，不得從現在的商品文件重新產生授權。僅在獨立維護中，從原保存 manifest 與原圖重算 fingerprint、與舊排程列完全一致，再核對當前商品後保存授權副本；任一不符停下，不改商品或舊 fingerprint。後續新 operation 由 intake 保存各自授權，不寫死本筆20元／5袋。
- 正式 adapter 唯讀查詢：避免為了讀資料而呼叫會執行建表／PRAGMA 的 constructor。此版本可 `Object.create(SQLiteStore.prototype)`，再指定 `database = new DatabaseSync(dbPath, {readOnly:true})`，使用既有 `.collection(...).orderBy('name').get()` 與 catalog `.where('published','==',true).get()`；這是後端查詢驗證，不宣稱人工 UI 驗收。
- 商務設定實際為 `shop_suite_commerce/settings`，不是 `shop_suite_settings/commerce`。
- catalog.updatedAt 保留 Firestore `timestampValue`，不是 stringValue。
- 上架腳本到期才執行，先一致性備份，在單一交易中驗證圖片、庫存守恆、reserved、線上通路啟用，僅改 catalog 與排程完成狀態；不增加庫存。外部管理者若已改為上架會報衝突並保留狀態，不盲覆寫。
- 這不是阻擋所有人手動提前上架的全域權限鎖；目前排程／建檔流程保證不提早公開，管理者仍應勿對此批按立即上架。
- 一次性日期timer已觸發後，新增商品需另行處理排程，不能假定會再觸發。主機離線時 Persistent 會在下次開機補跑，無法承諾離線當刻可用。

## 阻擋修正版的證據入口（2026-10-23）

- 遠端根目錄下 `private/scheduled-intake/sante-20261030/blocking-fix-20261023T040954Z/`：修改前兩個 `.py.before`、`production-before.sqlite`、兩份精確 `.diff`、`red.log`、`green.log`、`deployed-green.log`、`isolated.log`、`production-publish.log`、`production-readback.json`、`hashes.json`。
- 本機 `~/.hermes/shop-suite-pending/scheduled-release-fix/evidence/` 有同份證據，另有 `schedule.log`、`formal-adapter-readback.log`；驗證程式 `validate_deploy.py`、`verify_readonly.mjs` 在其上層工作目錄及遠端 `private/scheduled-release-blocking-fix-stage/`。這些維護腳本包含部署副作用／批次固定路徑，不可當一般建檔器盲目重跑。
- 當次正式回讀：商品 `intake-a66382f24f3fdd76c1769406`，20元／5袋，catalog.published=false，排程 pending、published_at=null；正式 adapter 後台排序可查，公開 published=true query 不含此商品。原圖 SHA256 `8b16caecd7405d709fee0cf0543f82e9530b05cc587ed0a15804cf7171f931be`（247027 bytes）。
- 當次 schema＋documents＋排程列的前後邏輯 SHA256 均為 `f6703cd54afa804d63591f6d06b3ade004f1118691a9b8768951192fa9e518d4`；證明該次維護未改正式 DB 內容／結構，不是未來持續不變的承諾。timer enabled/active，service oneshot inactive/Result=success；未更改 unit。

