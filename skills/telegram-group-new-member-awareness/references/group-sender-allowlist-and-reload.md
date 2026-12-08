# Telegram 群組 sender allowlist 與 gateway 重載診斷

## 適用情境

BotFather privacy mode 已處理、Bot 也在群組內，但某一位成員的一般群組訊息仍被 Hermes 記為 unauthorized；或設定已修改但不確定 gateway 是否讀到新值。

## 最小範圍修正

- 不要把目標 user ID 加入平台層級 `TELEGRAM_ALLOWED_USERS`，除非也確實要開放該使用者的 DM。
- 使用當前版本支援的群組 sender allowlist YAML 鍵（例如 `telegram.group_allow_from`）；確認它最後映射到 `TELEGRAM_GROUP_ALLOWED_USERS`。它只隔離群組與 DM，並不綁定單一 chat ID。若使用者只允許某人使用某一群，不可直接新增全群組 sender，也不可用 `group_allowed_chats`（授權該群全體）代替，或用全域 `allowed_chats` 無意中限制其他群的既有使用者。先確認版本是否有成員 × 群組的授權；沒有時明說範圍差異並確認取捨。
- 不要設定 `group_allowed_chats: *` 或全平台 `*` 來繞過單一 sender 授權。
- 修改前建立 config backup；修改後執行 `hermes config check`。

若現役 `telegram.group_allow_from` 為逗號分隔的純數字字串，可保留原型態、只追加一個已核實的 ID。先確認 `.env` 或服務環境未用同名 env 覆蓋 YAML；備份後核對差異，並驗證 DM allowlist 完全未改。Telegram 回傳的英文姓名有時與群組截圖不同；以同一 sender 的時間證據與已核實操作者的身分確認結合，不只看顯示名稱。

## 安全重載證據

在 macOS launchd 環境，先以唯讀命令確認實際服務：

```bash
launchctl print "gui/$(id -u)/ai.hermes.gateway"
```

只記錄 `path`、`state`、`pid`、`runs` 等非敏感欄位。成功重載應能在 gateway log 找到新的完整日期啟動序列：

- `Starting Hermes Gateway`
- Telegram connected
- `Gateway running`

若內建 restart 被安全機制攔截，不要把命令返回當成重載成功；以 launchd 狀態、PID/啟動時間及啟動日誌回讀為準。能用命令列驗證時，不必透過 Finder/Terminal UI 開新 shell；背景桌面自動化在 Retina 顯示器上可能有座標縮放差異。

## 日誌與 E2E

- 用完整日期（例如 `YYYY-MM-DD HH:MM`）切割重啟後的日誌，不要只搜尋時分；歷史日期可能有相同時間。
- 分開檢查：目標 sender 的新 inbound、`Blocked unauthorized user`、batch/agent、response/send。
- 沒有新的 blocked 紀錄不等於目標 sender 已通過；可能根本沒有收到他的訊息。
- 管理員自己的測試訊息不能證明 sender allowlist 命中。若代理無法代發目標帳號訊息，請目標帳號在群組送無敏感內容的測試文字，再核對其顯示名稱／user ID、gateway inbound 與實際回覆。
- 絕不把 token、密碼、完整 `.env` 或含敏感內容的原始訊息寫入 skill/reference；日誌摘錄只保留事件名稱、時間、sender/chat 識別及結果。
