# App 橋接工作流（聊天記帳 → 錢包小管家 App）

## 架構事實（2026-08-20 查證）

- App：<https://tkcy-personal-finance.web.app>，源碼 `repair-website/ams-source/public/personal-finance/`（本機 OneDrive 個人app 工作區）。
- **沒有雲端資料庫**：所有資料存於各瀏覽器自己的 localStorage（`app.js` 的 `saveState()` → `localStorage.setItem`）。換瀏覽器／裝置＝另一份資料；開無痕＝空白。
- Firebase Hosting 只託管靜態檔案；「線上版沒更新資料」不是部署問題，而是資料本來就不在雲端。
- Hermes／OpenClaw 只能產生事件包，不能遠端寫入任何使用者的 localStorage。

## 標準流程（每次聊天記帳後）

1. 對話中做預覽 → 使用者確認 → 產生 `cashflow-gatekeeper-events-v1` 事件包（務必含 `sourceKey`，如 `tg_20260820_advance_lunch_680`）。
2. 給使用者可直接複製的一行版事件包：
   `{"format":"cashflow-gatekeeper-events-v1","events":[{"eventType":"transaction.add","transaction":{"type":"expense","amount":680,"date":"2026-08-20","paymentMethod":"cash","category":"伙食","note":"代墊、待收回","sourceKey":"tg_20260820_advance_lunch_680"}}]}`
3. 指引：App → 設定 → 「AI 幫我記｜Hermes／OpenClaw 收件匣」→ 貼上 → 「先看看 AI 記了什麼」→「確認收下這些帳」。
4. 去重：`previewAgentBundle` 依相同事件或 sourceKey 擋重複，重複貼入只顯示 duplicates，安全。

## 事件包規則（App 端實作，finance-model.js）

- 格式：`cashflow-gatekeeper-events-v1`，`events` 最多 100 筆。
- 預覽與套用都必須帶 `maxDate`（Asia/Taipei 今天）；未來日期交易會被拒。
- 交易欄位：必要 `type`（expense/income/refund/transfer）、`amount`、`date`；選配 `paymentMethod`、`from`、`to`、`commitmentId`、`refundOfTransactionId`、`category`、`detail`、`note`、`sourceKey`。
- 條件規則：expense/refund 需 `paymentMethod` ∈ {cash, credit_card}；transfer 需 `from`=bank、`to`=credit_card；繳承諾款需 `from`=bank + `commitmentId`。

## 疑難排解：懷疑線上版沒更新

1. 比對部署是否一致：
   ```bash
   BASE="<個人app>/repair-website/ams-source/public/personal-finance"
   shasum -a 256 "$BASE/app.js"
   curl -s https://tkcy-personal-finance.web.app/app.js -o /tmp/remote_app.js && shasum -a 256 /tmp/remote_app.js
   ```
   雜湊相同 → 部署一致，問題是資料在 localStorage（見上）。雜湊不同 → 才是部署流程問題（走個人app 部署規則）。
2. 注意：`https://…/index.html` 會 302 導向 `/`，比對 `app.js` 即可。
3. 使用者若在「另一個瀏覽器」開 App 看不到帳，先確認是否同一瀏覽器／同機 profile。

## 對話端職責

- 對話中持續維護「已確認、尚未匯入 App」清單與更新後數字（現金、卡債、可動用）。
- 使用者下次從 App「複製給 AI 看」帶回新快照（`cashflow-gatekeeper-context-v1`）時，以 App 數字為準對帳；未匯入的事件重新提供事件包。
- 個人代墊記法：支出記原分類＋備註「代墊、待收回」；收回時記退款。公務代墊則用「公務代墊」專用類別，不混用。
