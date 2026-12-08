# TKCY 生態系整合速查（shop-suite / personal-* apps）

## 用戶端 Firebase 設定（唯一權威來源）
- `ams-source/public/shop-suite/app.js` 約 160 行的 `FIREBASE_CONFIG`：projectId `repair-website-20251213-v2`、authDomain `repair-website-20251213-v2.web.app`、storageBucket `...firebasestorage.app`、messagingSenderId `109083698742`。
- 工具讀取該檔時 apiKey 會被遮蔽（顯示 `***`）。要原樣複製整段設定，用腳本逐位元組複製（例如 `sed -n '160,167p' app.js` 直接寫入目標檔），**不要照終端機畫面重打**。

## Google 登入模式（沿用 shop-suite）
- Modular SDK v11.6.1 自 gstatic import：`initializeApp` → `getAuth` → 先 await `getRedirectResult(auth)` → `onAuthStateChanged` 監聽。
- Owner 判定（rules 與前端一致，見 `firestore.rules` 的 `isShopSuiteOwner()`）：`request.auth.token.email == "bibo1243@gmail.com"` 且 `email_verified == true` 且 `firebase.sign_in_provider == "google.com"`。

## Firestore 注意事項
- 業務集合放在 `artifacts/{appId}/public/data/<collection>/`；shop-suite 用 `shop_suite_*` 前綴。新 app 應使用自有前綴（如 `habit_bucket_*`）。
- `firestore.rules` 結尾有 deny-all catch-all（`match /{document=**} { allow read, write: if false; }`）——**任何新集合都必須先加明確 match 區塊**，客戶端才讀寫得到。改主庫 rules 屬高風險變更，走 candidate/rollback 流程。
- 完全隔離替代方案：開獨立 named Firestore database + 專屬 rules 檔（前例：`repair-website/personal-finance-inbox.rules`，只含自己的 isOwner 函式與集合，完全不動主庫規則檔）。

## AI Broker（personal-tasks 本地對話引擎）
- Broker URL：`https://tkcy-ai-trial-lab.web.app`；worker URL：`https://aitrialbroker-orw6hz5lxq-de.a.run.app`（來源：`ai/workbench.mjs` 的 DEFAULT_BROKER_URL / DEFAULT_WORKER_BROKER_URL）。
- 客戶端封裝：`ai/broker-client.mjs` 的 `createBrokerClient({ baseUrl, getToken })`：
  - `POST /v1/jobs`，body `{ kind: "chat", prompt, context: { action:"conversation", responseMode:"text", systemPrompt, ... }, model }` → 回 `{ id }`
  - `GET /v1/jobs/{id}` 輪詢至 terminal status（completed / awaiting_user_approval / deferred_low_power / cancelled）
- Token：Firebase ID token（`auth.currentUser.getIdToken()`）放 `Authorization: Bearer` header —— **POST 必帶**，無 token → 401「需要 Firebase 登入憑證」。`GET /v1/workers` 同樣要 Bearer。
- 權限閘：managed 名單 = bibo1243@gmail.com（`ai/ai-access.mjs` 的 AI_ALLOWED_EMAIL + aiAccessPolicy）；或使用者自設個人 API key（Gemini/DeepSeek/OpenAI 直連，`ai/personal-provider.mjs`）。

### 模型選擇（2026-08-25 實戰）
- **預設模型 `ornith:9b`**：Broker 端寫死的 fallback（`functions/job-broker-core.mjs` 的 `createJobDocument`：`input.model || "ornith:9b"`）——Mac worker（Ollama）沒有指定時就用它。
- 可用模型清單：`GET /v1/workers`（Bearer 必帶）→ `{workers:[{models:[...], ollamaReady, lastSeenAt, disabledAt}]}`。過濾掉 `disabledAt` 與停用 worker 後彙集所有模型名。
- 指定模型：`POST /v1/jobs` body 帶 `model: "<名稱>"`；空字串 = 用預設。工作建立當下就綁定模型。
- 客戶端 UI 模式（personal-habits 已用）：抽屜開啟時拉 `/v1/workers` → `<select>` 列模型 → 偏好存 localStorage → 送出時帶入。未登入/清單空時顯示提示而非隱藏。

### CORS 白名單（新網站接 Broker 前必改，2026-08-25 實戰）
- 白名單原始碼：`個人app/ai-trial-lab/functions/cors-policy.mjs`。`DEFAULT_ALLOWED_ORIGINS` 列正式來源；preview 用 regex 常數（`PERSONAL_TASKS_PREVIEW_ORIGIN` 等）＋在 `originIsAllowed()` 加一行 `.test()`。也可用環境變數 `AI_TRIAL_ALLOWED_ORIGINS`（逗號分隔）補充。
- 已加入（2026-08-25）：`https://tkcy.web.app`、`https://tkcy.firebaseapp.com`、regex `/^https:\/\/tkcy--[a-z0-9-]+\.web\.app$/u`（涵蓋所有 tkcy preview channel）。
- 部署：`cd 個人app/ai-trial-lab && npm run check && npm test && firebase deploy --only functions --project repair-website-20251213-v2`（115 測試全綠才上）。
- 症狀對照（重要）：白名單沒過 → curl 看到 403 `{error:"origin_not_allowed"}`，但**瀏覽器端只顯示 "Failed to fetch"**。連 `GET /v1/health` 都被 origin 閘擋（非白名單來源回 403）。診斷口訣：瀏覽器 "Failed to fetch" 先 `curl -H "Origin: <站點>" <broker>/v1/health -D -` 看 access-control-allow-origin，分辨 CORS vs 斷線。

## 線上探測陷阱
- 主站 `cleanUrls: true`：`/x/index.html` 會 301 到 `/x/` —— 判斷 404 前先 `curl -sL` 跟隨轉址。
- **Hosting 對無斜線目錄網址不做轉址**：`/personal-habits` 直接 200（不導向 `/personal-habits/`），相對路徑資源（`styles.css`、`app.js`）會解析到父目錄而 404。本地 `python3 -m http.server` 卻會 301 補斜線 → 本地煙霧測試過、上線破版的典型案例。解法：分享/書籤一律用帶斜線網址；ES module import 必須保留 `./` 前綴（bare specifier 瀏覽器直接拋「Failed to resolve module specifier」）。
- `/shop-suite/` 根路徑是 404，但 `/shop-suite/admin`（無斜線）正常回 200。
- 線上檔案版式可能與本地樹不同：本地 admin.html 引用的 `app.js?v=<ver>` 帶版本參數路徑在線上曾回 404。驗證一律以實際抓到的 HTML 所引用路徑為準，不要假設本地結構＝線上結構。
