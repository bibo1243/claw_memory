# 線上版功能核對（2026-09-17）

## 線上端點

- `https://tkcy.web.app/shop-suite/accounts.html`
- 正式站台：`https://repair-website-20251213-v2.web.app/shop-suite/accounts.html`

兩個 Firebase 入口的 `accounts.html` 和 `commerce-client.js` 目前均轉址到 `https://106.55.18.124/shop-suite/` 下同名檔案，和直接開啟 IP 的內容雜湊一致。這只確認入口與前端版本一致，不等於購物與後台名單查詢使用相同資料來源。若本人今天仍能以同一信箱重新登入並載入商品，而刷新清除篩選後管理名單仍缺列，請授權管理員用登入 UID 對照現役 `getShopStorefront` 判定與 `membersSnapshot` 回傳結果，先定位漏列或資料來源落差，不要重複建帳。線上檔案回讀確認：

- `accounts.js` 含 `membersSnapshot`、`saveMember`、`setMemberStatus`、`saveInventoryRole`。
- `accounts.html` 含「直接開通」與「停用」相關介面。
- `commerce-client.js` 含 `sendPasswordResetEmail`。
- `index.html` 含「忘記密碼？寄送重設信」。
- 未見帳號權限頁提供 `deleteUser`、直接設定其他使用者密碼或管理員密碼變更介面。

## 騰訊正式站：商品列表有、圖片無

- 舊 Firebase 站台入口可能轉址到 `https://106.55.18.124/shop-suite/`，請先確認實際服務與同源 API。`getShopStorefront` 與 `getShopStoreImage` 在搬遷架構中各載入自己的 commerce 版本；摘要、照片、多人連線是不同請求，不可用其中一個狀態推論另外兩個。
- 用隔離的已驗證、開通、正確綁定會員比較：一個沒有、另一個有 `passwordChangeRequired`。重現後者商城列表 200、照片 403「首次登入請先變更初始密碼」，不是圖檔遺失。不要自行清除會員旗標、修改密碼或開放匿名圖片；若要讓已能購物者一律讀到已上架照片，因牽涉現有驗證規則，先請使用者確認政策。只共享已上架商品與商城列表的資格，未上架、未登入、未核准、停用、驗證失敗及綁定不符仍不得從一般會員端取得照片。

- 部署驗收：以隔離 HTTP 測試重現一個已開通帳號列表成功但照片拒絕，再驗證兩類會員回傳相同圖檔，以及未登入、未核准、停用、未驗證、綁定不符和未上架照片仍受保護。正式驗證以一致性快照、已部署的商品圖片程式及正式圖片檔核對兩類會員，再查公開入口與未登入取圖結果。快照測試不等於操作實際會員瀏覽器；若有單一商品無圖片，另驗原圖與下載失敗快取。

## 權威來源檔案

`/Users/leegary/Library/CloudStorage/OneDrive-TKCY (2026-6-27 下午3:16)/個人app/repair-website/ams-source/public/shop-suite/`

主要檔案：

- `accounts.html`：管理者入口、帳號權限頁面與欄位。
- `accounts.js`：會員名單、開通／停用／重新開通、物資清單權限與新帳號審核設定。
- `commerce-client.js`：Firebase Auth 連線、登入與 `sendPasswordResetEmail`。
- `index.html`：電子郵件登入表單與密碼重設按鈕。
- `storefront.js`：註冊、登入、重設信觸發與使用者訊息。

## 重要資料模型差異

- 商店會員文件／權限狀態：控制是否能使用內部商店。
- Firebase Authentication 使用者：控制登入身份、登入信箱與密碼。
- 變更前先判斷目標是撤銷商店權限，還是處理 Auth 帳號；不能把一層的成功當成另一層已完成。

## 驗證與安全結論

密碼重設是寄到目前登記信箱的 Firebase Auth 流程，不是可任意指定收件人的一般通知。若需改登入信箱，必須另走正式帳號變更／新信箱驗證流程；不能把重設信寄到未登記的替代信箱來繞過身分驗證。
