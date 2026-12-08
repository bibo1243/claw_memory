---
name: mac86-tunnel-sites
description: 部署或更新放在 .86 Mac（garylee）上、經獨立 Cloudflare Tunnel 對外的網站。適用 social.tkcy.org、社資組工作台，以及任何 ~/apps 變更必須避開 tkcy-86、tkcy-tasks、preview、蓮心通道的時候。
---

# .86 Mac 通道網站

這台電腦上的對外網站各自有獨立 tunnel 與 launchd。改一個站時，不要重啟或改寫其他通道。

## 連線

- 主機：`garylee@192.168.3.86`
- 金鑰：`~/.ssh/id_ed25519`
- `~/.ssh/jiaji_backup_86` 對這個帳號會被拒絕，不要先拿它試。
- 詳細驗證記錄與照片位置盤點見 [references/ssh-connection-and-photos.md](references/ssh-connection-and-photos.md)。

## 社資組工作台（social.tkcy.org）

- 目錄：`~/apps/social`
- 靜態檔：`public/`。改 HTML、CSS、JS 不用重啟。HTML 不快取；JS/CSS 快取一小時，所以要換新檔名，不要覆寫舊的 `workbench-v1.*`。
- 本機服務：`127.0.0.1:8792`，launchd `org.tkcy.social-web`
- 通道：`~/.cloudflared/config-social.yml`，launchd `org.tkcy.cloudflared-social`
- API 與靜態檔在同一個 `serve.py`。改 `serve.py` 或 `workbench_api.py` 時，只重啟 `org.tkcy.social-web`。不要改 `config.yml`、`tkcy-tasks.yml`、`tkcy-dev.yml`，也不要重啟其他 tunnel。
- 資料：`data/workbench.json`，權限 600。不可放到 `public/`。
- 覆寫前先把 `serve.py` 與 `public/` 複製到 `~/apps/social/backups/`。
- 卡片、權限與個資邊界見 [references/social-workbench.md](references/social-workbench.md)。

## 部署順序

1. 備份。
2. 上傳檔案。`mkdir` 目標目錄後再把指令輸出導向檔案；目錄不存在時，shell 重導向會在程式執行前失敗。
3. 若改了 Python，先在遠端 `python3 -m py_compile`。系統 Python 是 3.9，不要用 `hashlib.scrypt`。工作台不設通行碼，不要加回雜湊登入。
4. 需要時才 `launchctl kickstart -k gui/$(id -u)/org.tkcy.social-web`。重啟後先等服務真的在聽，再 curl。
5. 驗證本機 `http://127.0.0.1:8792/api/health`，再驗證公開網址。

## 公開網址驗證

Cloudflare 會擋 Python `urllib` 的預設 User-Agent，回 1010。用 `curl`，或加上瀏覽器 User-Agent 與 `Origin: https://social.tkcy.org`。登入驗證只印卡片數量與第一張標題，不要印通行碼。

## 通行碼

社資組工作台不設通行碼。選名字即可進入，不要再產生、保存或私訊通行碼。群組訊息不得附任何通行碼。若機器上還有舊的明文通行碼檔，直接刪除，不要讀進對話。
