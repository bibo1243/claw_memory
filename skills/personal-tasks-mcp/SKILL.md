---
name: personal-tasks-mcp
description: "連接與維護個人任務管理網站 (tkcy.web.app/personal-tasks) 的 MCP 伺服器：OAuth 授權、權杖刷新代理、Hermes 註冊與疑難排解。"
version: 1.0.0
---

# 個人任務 MCP（personal-tasks MCP）

遠端 MCP：`https://repair-website-20251213-v2.web.app/api/personal-tasks/mcp`（OAuth 2.1 + PKCE 保護，60 個工具）。

## 架構（已設定完成）
- Hermes 以 **stdio 代理** 連接：`~/.hermes/scripts/pt_mcp_stdio_proxy.py`
  - 讀 stdin JSON-RPC → 帶 `Authorization: Bearer` 轉發到遠端
  - access_token 1 小時過期；代理用 refresh_token 自動刷新，存回 `~/.hermes/personal-tasks-mcp-tokens.json`（0600）
- Hermes 註冊名稱 `personal-tasks`，工具前綴 `mcp_personal_tasks_*`
- OAuth client（動態註冊的 public client）：`ptmcp_client_-5neECMPeqS8WwwBeRbF2BH-`，redirect `http://127.0.0.1:8765/callback`

## 重新授權流程（token 失效／被撤銷時）
1. 執行 `python3 ~/.hermes/scripts/pt_mcp_oauth_flow2.py`（背景跑，等 45 分鐘）
   - 會開瀏覽器授權頁 → 使用者 Google 登入 + 同意 → 本機 callback 收 code → 換 token 存檔
   - 備援：把最終 callback 網址寫入 `~/.hermes/scripts/pt_oauth_paste.txt` 也會被接收
2. 完成後 `hermes mcp list` 或開新 session 驗證

## 授權頁的坑（重要）
- authorize 網址**必須帶 `resource` 參數**（值 = MCP URL），否則顯示「授權要求不完整」
- **scope 不支援 `openid`**（會紅字「不支援的權限」）；用 `offline_access` + `tasks:*` 即可
- **token 換發也必須帶 `resource`**，否則 400「code、client_id、redirect_uri、code_verifier 與 resource 都是必填」
- 本機 listener 收到非 `/callback` 路徑（favicon 等）或舊 state 要忽略，不可結束程式
- 使用者按到舊分頁的同意會造成 state 不符 → 請他只開最新連結

## 驗證方式
```bash
# initialize 應回 serverInfo personal-task-manager v2.3.0
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"x","version":"1"}}}' | python3 ~/.hermes/scripts/pt_mcp_stdio_proxy.py
```

## MCP 工具未載入時
同一 proxy 可直呼全部 60 個工具（`initialize` → `notifications/initialized` → `tools/call`，回應一樣是雙層 JSON）；現成操作範本見技能 `personal-tasks-ops` → `scripts/pt_rpc.py`。

## 撤銷
網站「AI 安全連線（OAuth/MCP）」頁面（tkcy.web.app/personal-tasks 的外部連線區）可撤銷；撤銷後需重新走授權流程。

## 相關治理
此 MCP 屬 repair-website / personal-tasks 系統；變更其 API 或部署需遵循 personalapp-critical-change-governance 與 firebase-hosting-deploy 技能。