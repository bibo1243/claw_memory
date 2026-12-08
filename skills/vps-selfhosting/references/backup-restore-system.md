# 備份與回溯體系（2026-10-03 建，personal-habits 實錄）

三層備份：小時級 VPS 本地 → 每日 Mac 離機 → 整機快照（手動）。

## 層級總覽

| 層 | 排程 | 位置 | 保留 | 覆蓋 |
|---|---|---|---|---|
| 小時備份 | cron `0 * * * *`（VPS） | `/opt/personal-habits-backups/hourly/` | 48 份（≈2 天） | db＋photos |
| 離機拉取 | Hermes cron `0 4 * * *`（Mac） | OneDrive `個人app/personal-habits-backups/` | 14 天 | db＋photos |
| 整機快照 | 手動（API） | 騰訊雲 | 永久（手動管） | 整台機器 |

模板：`templates/hourly-backup.sh`（VPS 端）、`templates/mac-pull-backup.sh`（Mac 端）。
Hermes cron job id：`ff64373af750`（CLI/TUI 建立時注意 deliver 是 local-only，不會主動通知——這是拉取型任務，本來就不需要通知）。

## 為什麼不用騰訊自動快照

輕量伺服器 API（2020-03-24 與 2023-07-28 版）**都沒有** AutoSnapshotPlan 系列動作（`CreateAutoSnapshotPlan`/`DescribeAutoSnapshotPlans` 全部 InvalidAction；CBS 2018-08-01 也沒有）。輕量的自動快照只能在 console 手動開。所以自動化走自建備份腳本——粒度反而更細（一小時 vs 一天）。

## 騰訊雲 API 呼叫（API 金鑰在手時）

Gary 會把 SecretId/SecretKey 給你（2026-10-02 給過，存 `~/.hermes/.env`，`chmod 600`）。用 TC3-HMAC-SHA256 簽名，Python 標準庫就能做，不用 SDK：

```
service=lighthouse, host=lighthouse.tencentcloudapi.com, version=2020-03-24, region=ap-guangzhou
POST https://lighthouse.tencentcloudapi.com
Header: X-TC-Action / X-TC-Version / X-TC-Timestamp / Authorization(TC3-HMAC-SHA256 ...)
```

已驗證可用的動作：
- `DescribeInstances` — 實例列表（InstanceId、IP、規格、到期日）
- `CreateInstanceSnapshot` `{InstanceId, SnapshotName}` — 手動快照，回 `SnapshotId`
- `DescribeSnapshots` `{SnapshotIds:[...]}` 或 `{Limit}` — 快照狀態（CREATING→NORMAL）

現役還原點：`lhsnap-3dkwj6w7`（init-deploy-done-20261002），實例 `lhins-ibq9x2w7`。

## 回溯流程（Gary 說「回溯到 X 時間」時）

**資料回溯（最常見，30 秒）：**
1. 選備份：`ssh ubuntu@106.55.18.124 'ls -1t /opt/personal-habits-backups/hourly/'` 對時間戳挑
2. 驗證：`sqlite3 <file> "PRAGMA integrity_check;"` → ok；順手 `SELECT COUNT(*) FROM docs` 確認份量合理
3. 覆蓋：`cp <backup> /opt/personal-habits-server/data/habits.db && chown www-data data/habits.db`
4. 重啟：`sudo systemctl restart personal-habits`
5. 驗證：登入 API 讀 state，比對文件數

**整機回溯（機器炸了才用）：** 用快照 ID 在 console/API 重建——注意公網 IP 會變，要更新 DNS／通知用戶。

## 陷阱

- **www-data 跑備份會 SQLITE_CANTOPEN**：www-data 對 root 建的備份目錄無寫權限。備份目錄 `chown ubuntu`，腳本用 ubuntu 跑，readonly 開 db 沒有權限問題。
- **cron 掛上後先手動跑一次**：`sudo /usr/local/bin/hourly-backup.sh`，看 exit=0＋ls 備份目錄＋backup.log 有記錄，才算裝好。
- **照片 tar 要 sudo**：photos 目錄 root 擁有（上傳由 www-data 寫），ubuntu 直接 tar 會讀不到部分檔案——腳本內已用 `sudo tar`。
- **OneDrive 路徑含空格**：Mac 端腳本的 DEST 整體引號，`du`/`cp` 每個引數各自引號；漏一處就會被空格切兩半。
- **驗證備份裡真有資料**：sqlite3 開備份檔 `SELECT email FROM users`——第一次實測就靠這個確認 3 帳號 18 文件都在。
