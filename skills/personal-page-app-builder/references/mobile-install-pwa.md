# 手機安裝個人 app（PWA on phones，含華為分支）

Session 來源：2026-10-02 Gary 要把壞習慣存錢桶裝進一台華為手機。結論：這類 app
是 Firebase Hosting 上的 PWA，「安裝」的正確方式取決於手機能力，先分類手機再動作。

## 先判斷手機類型（決定一切）

到 設定 → 關於手機 看版本字樣：

| 版本字樣 | 底層 | 安裝方式 |
|---|---|---|
| HarmonyOS NEXT / 鴻蒙 5.0（純血鴻蒙） | 不含 Android | **不能裝 APK、adb 連不上**，只能瀏覽器「加入桌面」 |
| HarmonyOS 4.x / EMUI 12+ | Android 底層 | 瀏覽器「加入桌面」最順；要電腦代操作才需要 adb |

## 標準安裝流程（所有手機，零工具）

1. 手機瀏覽器（華為瀏覽器/Chrome 皆可）開 `https://tkcy.web.app/personal-habits/`
   （其他 app 換路徑：personal-tasks / personal-finance / getnote-browser）。
2. 瀏覽器選單 →「加入桌面／添加到主屏幕」。
3. 桌面出現獨立圖示，點開全螢幕 standalone；資料走雲端同步，換裝置不丟。

personal-habits 的 PWA 資產已齊（manifest.webmanifest：name/short_name「壞習慣存錢桶」、
display:standalone、192+512+maskable 圖示、zh-Hant），不需要另包 APK/Cordova。
注意：源碼 index.html 目前沒註冊 Service Worker（live sw.js 為 404）——加入桌面仍可
用，但離線開啟會落在瀏覽器錯誤頁；若 Gary 要離線可用，需補一個快取 app shell 的
sw.js（屬 UI/功能變更，走 grill-me）。

## 電腦端 adb 代裝（僅 EMUI/一般鴻蒙；2026-10 實測筆記）

- 前置（手機）：關於手機 → 連點版本號 7 下 → 開發人員選項 → 開「USB 偵錯」；
  插線後 USB 用途選「傳輸檔案」才會跳授權視窗。
- **排錯順序**：`system_profiler SPUSBDataType | grep -iA8 huawei` 先看裝置有沒有
  出現在 USB 匯流排——完全沒出現＝線是充電線或沒選傳輸模式，**不是**授權問題；
  有出現但 `adb devices` 空＝等手機上的授權彈窗。無線偵錯探測：`adb mdns services`。
- 本機 adb 版本不匹配訊息（`adb server version (40) doesn't match this client (41)`,
  brew cask android-platform-tools 對上舊 daemon）會自動 kill/restart server，屬正常
  現象，重跑 `adb devices` 即可，不用修。
- 連上後代操作：`adb shell am start -a android.intent.action.VIEW -d <URL>` 開網址，
  再引導使用者點「加入桌面」。
