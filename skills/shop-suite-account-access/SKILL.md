---
name: shop-suite-account-access
description: "管理與診斷『慈馨內部商店』帳號權限、電子郵件驗證、密碼重設與停用流程；區分商店權限與 Firebase Authentication 帳號，避免以管理權限繞過身分驗證或直接處理使用者密碼。"
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [shop-suite, account-access, firebase-auth, email-verification, password-reset, member-management]
    related_skills: [shop-suite-inventory-intake, ams-portal-deployment, personal-page-app-builder, computer-use]
---

# 慈馨內部商店帳號與權限管理

## 何時使用

當使用者詢問或要求處理以下事項時使用：

- 內部商店使用者開通、停用、重新開通
- 物資清單管理權限授予／撤銷
- 電子郵件驗證信、密碼重設信未收到
- 其他使用者的密碼變更、刪除帳號或恢復登入
- 區分「商店權限」與「Firebase Authentication 登入帳號」

## 核心安全邊界

1. **不可代輸入、設定、傳遞或回報使用者密碼。** 特別不可把弱密碼（例如 `000000`）當成管理流程或暫時密碼。
2. **不可把密碼重設／驗證信寄到未登記的任意信箱。** Firebase Auth 的重設信只能寄到該登入帳號目前登記的信箱；若需改信箱，必須先依正式帳號變更與新信箱驗證流程處理。
3. **不可把「停用商店權限」說成「刪除登入帳號」。** 兩者是不同層級的操作。
4. **不以管理者身分繞過電子郵件驗證、直接取得或設定他人密碼。** 若確有帳號救援需求，交由授權 Firebase 管理員依正式後台／Admin SDK 流程執行，且使用一次性隨機強密碼與強制換密碼策略。
5. 若收件人、帳號歸屬或操作目的不明，先澄清；不要將通知信、驗證信、密碼重設信混為一談。

## 目前線上商店可做的操作

帳號權限頁：

- `https://tkcy.web.app/shop-suite/accounts.html`
- 對應正式站：`https://repair-website-20251213-v2.web.app/shop-suite/accounts.html`

以授權管理者 Google 帳號登入後，按「更新名單」：

| 狀態／控制項 | 實際作用 |
|---|---|
| 待核准 → 開通 | 建立／開通商店使用權限 |
| 已開通 → 停用 | 撤銷商店權限，不刪除 Firebase Auth 登入帳號 |
| 已停用 → 重新開通 | 恢復商店權限 |
| 授予／撤銷物資清單管理 | 控制商品、庫存、分類、標籤與照片管理權限；不等於帳號管理權 |
| 新帳號審核 | 控制完成電子郵件驗證的新帳號是否仍需管理者核准 |

此頁目前沒有「替其他使用者直接設定密碼」或「刪除 Firebase Auth 使用者」功能。

遇到「建檔及列印帳單」的請求，先區分商品／物資建檔與訂單列印：正式站 `accounts.js` 的「授予物資管理」明列不含帳號、訂單及商店設定；配送訂單與分貨單列印在 `allocations.html#orders`。帳號頁未見獨立授予訂單配送或列印的選項。`commerce-client.js` 的通用 `canManage` 也可能由物資管理權觸發；前端能進頁不代表後端允許讀取訂單、更新狀態或回覆留言。判定實際權限需核對現役 `manageShopCommerce` 各動作的伺服器授權，勿用前端入口代替。不要以完整管理者替代最小權限；群組內請求如無可驗證的帳號授權依據，先由商店管理者確認再變更。

## 帳號權限頁找不到成員

先按「更新名單」確認沒有出現讀取失敗，再按「清除篩選」並在「搜尋成員」輸入完整信箱。搜尋涵蓋後端回傳名單的所有分頁，但不會查詢完整 Firebase Auth 目錄；「待核准／已開通／物資管理」等快速篩選可能藏起「已註冊」或一般成員。若無符合項目，請本人以該信箱登入正式商店，依提示完成信箱驗證並送出姓名、機構及單位的會員申請（如有提示）。已完成仍缺列時，由授權管理員分別核對正式站 Firebase Auth 登入紀錄與商店會員／綁定資料；不要直接判定未註冊、重複新增帳號或變更權限。

正式入口若轉址至騰訊現役站，勿以舊 Firebase Auth/Firestore 查無資料當成結論。參考 `shop-suite-inventory-intake` 的 `references/active-backend-migration.md`，先確認現役 systemd 與 SQLite，再透過既有授權通道以 `mode=ro` 比對指定訂單 `ownerUid`、`auth_users`、`shop_suite_members` 與 `shop_suite_inventory_roles`；只回報匹配與狀態，不輸出完整 UID、訂單個資或認證記錄。現役 `membersSnapshot` 以 `listRegisteredAccounts` 為主再合併會員；`registeredAccountView` 會先排除 Auth 顯示名稱空白的帳號，即使會員資料有姓名且已開通。驗證時應檢查 Auth 與會員兩處的名稱是否分開，不重建帳號、不將補名單與授權混做。訂單快照只回傳給 `canReadOrders`，更新狀態與回覆留言另受 `canManageAccounts` 限制；物資角色兩項皆無。查詢原因時不變更正式資料或權限。

## 密碼與驗證的正確流程

### 使用者自行重設密碼

1. 在商店登入頁輸入目前登記的登入信箱。
2. 按「忘記密碼？寄送重設信」。
3. 到該信箱（含垃圾郵件、促銷分類與郵件規則）開啟重設連結。
4. 設定唯一、隨機、至少 12 位的強密碼，並啟用密碼管理器。

目前前端 `commerce-client.js` 使用 Firebase `sendPasswordResetEmail(auth, email)`；登入頁的提示訊息是「已寄出密碼重設信，請檢查信箱」。

### 電子郵件驗證未收到

先確認：

- 登入信箱拼寫與帳號完全相同。
- 垃圾郵件、促銷分類、郵件自動轉寄／封鎖規則。
- Firebase Authentication 的 Email/Password provider 已啟用。
- Firebase Auth 電子郵件範本、寄件網域與 SPF/DKIM/DMARC 設定。
- 使用者是否已完成註冊，以及是否受商店後端的會員審核規則限制。

不要把認證信改寄至另一個未登記信箱；那不是安全的替代方案。

## 帳號刪除與權限撤銷

- 只是讓使用者不能進入商店：使用帳號權限頁的「停用」。
- 要永久刪除 Firebase Auth 登入帳號：目前商店帳號權限頁不支援，需由授權 Firebase 管理員在 Firebase Console 的 Authentication → Users 或受控 Admin SDK 流程執行。
- 永久刪除前先確認會員文件、訂單、庫存操作紀錄與歷史資料是否需要保留；優先停用而非刪除。
- 完成任何後台操作後，回讀 Auth 使用者狀態與商店會員狀態，確認沒有出現「登入帳號已刪除但會員資料仍有效」或反向孤兒資料。

## 使用原始碼／線上功能核對

當使用者問「目前系統到底能不能做」時，先檢查線上版與權威來源，不要只憑一般 Firebase 印象回答：

- 權威來源：`.../個人app/repair-website/ams-source/public/shop-suite/`
- 帳號頁：`accounts.html`、`accounts.js`
- Auth 客戶端：`commerce-client.js`
- 登入頁：`index.html`、`storefront.js`
- 目前功能摘要與驗證證據：參考 `references/current-production-capabilities.md`

重點判斷：帳號頁呼叫的是 `membersSnapshot`、`saveMember`、`setMemberStatus`、`saveInventoryRole`、`saveMembershipSettings`；看到這些並不代表存在密碼管理 API。

## 回覆格式

遇到帳號管理問題時，先用一句話區分層級：

- 「這是商店權限操作」或
- 「這是 Firebase 登入帳號／密碼操作」

接著提供可執行的安全流程，並明確說明目前頁面支援與不支援的功能。不要聲稱已寄信、已改密碼、已刪除帳號，除非取得可驗證的寄件結果、Auth 使用者 ID／狀態或後台回讀證據。
