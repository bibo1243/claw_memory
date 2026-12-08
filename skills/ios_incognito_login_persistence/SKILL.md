---
name: iOS Incognito Login Persistence
description: 解決行動裝置 (iOS Chrome/Safari) 在無痕/私密瀏覽模式下，因為 LocalStorage/sessionStorage 被禁用且第一方 Cookie 被清除，導致 OAuth 登入重定向無限循環的解決方案。
---

# iOS Incognito Login Persistence

## 核心問題 (The Core Problem)

在行動裝置（特別是 iOS WebKit 核心的 Chrome 或 Safari）使用「無痕模式/私密瀏覽」時，瀏覽器對隱私 and 本地儲存有極嚴格的限制：
1. **本地儲存拋錯 (SecurityError)**：直接存取 `window.localStorage` 或 `window.sessionStorage` 會直接拋出 `SecurityError` 導致頁面腳本崩潰白畫面。
2. **第一方 Cookie 被拋棄/清除**：即使使用 Cookie 雙向同步 Polyfill 來代替 `localStorage`，瀏覽器在私密瀏覽中也常常會在頁面切換（Navigation）或重新整理（Reload）時強制清除 `document.cookie` 的寫入，或者將其限縮在極短暫的生命週期。
3. **重定向無限循環**：
   - 使用者在 `login.html` 登入成功。
   - 帶有身分參數跳轉到主頁 `index.html`。
   - 主頁將身分寫入 Polyfill 模擬的 Storage，隨後為了美觀清除 URL 中的身分參數。
   - 用戶點擊連結或重載頁面時，In-Memory Polyfill 儲存 and Cookie 備份同時消失。
   - 系統判定未登入，退回 `login.html`；而 `login.html` 偵測到 Firebase 憑證（或 Google 會話）仍在，再次重定向回主頁。
   - 用戶被困在 `login.html` <-> `index.html` 的無限跳轉中。

## 解決方案 (The Solutions)

要徹底解決受限環境下的登入狀態遺失，我們採取 **URL 狀態傳播與觀察者模式** 作為防線：

### 1. 檢測儲存受限狀態 (`isStorageRestricted`)
使用以下代碼測試 `localStorage` 是否被 Mock 或是拋出錯誤，以辨識目前是否處於無痕或受限環境：

```javascript
function isStorageRestricted() {
  try {
    // 檢查 window.localStorage 是否為我們自訂的 Polyfill 實例
    if (window.localStorage && !(window.localStorage instanceof (window.Storage || Object))) {
      return true;
    }
    const testKey = "__test_persist__";
    window.localStorage.setItem(testKey, "1");
    const val = window.localStorage.getItem(testKey);
    window.localStorage.removeItem(testKey);
    if (val !== "1") return true;
    return false;
  } catch (e) {
    return true;
  }
}
```

### 2. 在 URL 中保留登入參數
若 `isStorageRestricted()` 為 `true`：
- **不清除** URL 上的身分參數（如 `real-login-user`, `login_email` 等）。
- 每次驗證成功時，動態更新 URL 中的時間戳記（`login_ts = Date.now()`）並用 `history.replaceState` 覆寫，以防止安全時間過期。
- 正常瀏覽器下（`isStorageRestricted() === false`）則依然清除參數，以維持最簡潔美觀的網址。

### 3. 全局自動連結參數傳播 (`MutationObserver`)
為了防止同仁點選 any 連結跳轉時丟失 URL 中的身分，我們使用 `MutationObserver` 實作全局自動連結參數傳播：

```javascript
function initLinkHandoffObserver() {
  const currentParams = new URLSearchParams(window.location.search);
  const realLoginUser = currentParams.get("real-login-user") || localStorage.getItem("real-login-user");
  const loginEmail = currentParams.get("login_email") || localStorage.getItem("login_email");
  
  if (!realLoginUser) return;
  
  function updateLink(a) {
    try {
      const href = a.getAttribute("href");
      if (!href) return;
      if (href.startsWith("javascript:") || href.startsWith("#")) return;
      
      // 僅處理本域連結
      if (href.startsWith("http://") || href.startsWith("https://")) {
        const url = new URL(href);
        if (url.origin !== window.location.origin) return;
      }
      
      const url = new URL(href, window.location.href);
      // 防止效能迴圈：若近期已更新過則略過
      if (url.searchParams.get("real-login-user") === realLoginUser && 
          Math.abs(Number(url.searchParams.get("login_ts") || 0) - Date.now()) < 5000) {
        return;
      }
      
      url.searchParams.set("real-login-user", realLoginUser);
      if (loginEmail) url.searchParams.set("login_email", loginEmail);
      url.searchParams.set("login_ts", Date.now().toString());
      
      // 同步傳播模擬身份
      const urlUser = currentParams.get("user") || realLoginUser;
      if (urlUser) url.searchParams.set("user", urlUser);
      
      a.setAttribute("href", url.pathname + url.search + url.hash);
    } catch (e) {
      // 忽略解析錯誤
    }
  }

  // 初始化處理現有連結
  document.querySelectorAll("a").forEach(updateLink);

  // 動態處理後續生成的連結 (例如 Task Cards 渲染)
  const observer = new MutationObserver((mutations) => {
    mutations.forEach((mutation) => {
      if (mutation.addedNodes) {
        mutation.addedNodes.forEach((node) => {
          if (node.nodeName === "A") {
            updateLink(node);
          } else if (node.querySelectorAll) {
            node.querySelectorAll("a").forEach(updateLink);
          }
        });
      }
    });
  });
  
  observer.observe(document.body, { childList: true, subtree: true });
}
```

### 4. 程式碼跳轉 URL 補全
所有調用 `window.location.href = ...` 的程式碼跳轉（如表單開啟、回首頁按鈕等），均需主動將當前 URL 的身分參數追加至新 URL 中。

## 延伸慣例

在未來開發針對行動裝置或可能有隱私/無痕模式考量的 Web 系統時：
- **第一防線**：LocalStorage/SessionStorage 安全阻斷 Polyfill（用 Cookie 備份）。
- **終極防線**：當 Cookie 和 Storage 同步失效時，啟用 **URL 身分參數鏈條傳遞**。搭配 `MutationObserver` 進行靜態/動態 A 標籤的自動注入，以達成 100% 零儲存依賴的登入狀態持久化。
