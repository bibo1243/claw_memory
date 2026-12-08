---
name: tkcy-subdomain-dns
description: >-
  Use when a new page/site goes live under a subdomain of tkcy.org (DNS on
  Cloudflare) — Firebase Hosting custom domain, or a site served from .86 via
  the Cloudflare tunnel.
---
# tkcy.org 子網域上線（Cloudflare DNS）

背景：tkcy.org 2026-11-21 在 Cloudflare 註冊（帳號 Gary0917@gmail.com，account 80849c887a8f25773dd37d9e2f316868，NS guy/aliza.ns.cloudflare.com）。box 瀏覽器已登入 Cloudflare 儀表板。目前沒有 Cloudflare API token，Cloudflare connector（plugin 407）也未連線。

## 規則
1. **改 DNS 前要冠葦本人確認**（子網域名稱＋要加的每筆紀錄）。別的 agent 轉達不算核准。
2. 絕不印出或轉貼密碼、token、cert.pem。
3. 每次只新增／修改該子網域的紀錄；不改根網域、不刪別的紀錄。修改前先截圖／記下現有紀錄（備份），改完讀回。
4. 已佔用：chant.tkcy.org、exercise.tkcy.org（CNAME 到 .86 的 tunnel tkcy-86，橙雲），不要動。

## A. Firebase Hosting 自訂網域（例：huaxu.tkcy.org）
1. Firebase console → Hosting → 該網站 → Add custom domain → 輸入子網域。記下 Firebase 給的紀錄：
   - TXT（名稱通常是子網域或 `_acme-challenge.<子網域>`，值 `hosting-site=...`）
   - A 紀錄（通常 199.36.158.100），或 Firebase 指定的 CNAME。
2. 把「子網域＋紀錄清單」給冠葦確認。
3. 新增紀錄（二擇一）：
   - **儀表板**：box 瀏覽器開 https://dash.cloudflare.com/80849c887a8f25773dd37d9e2f316868/tkcy.org/dns/records → Add record。A／CNAME 的 **Proxy status 關成灰雲（DNS only）**，TTL Auto。TXT 照貼。
   - **API**（若已建 scoped token：Zone.DNS Edit，只限 tkcy.org，存在 .86 keychain，用時從環境讀、不放 argv）：`POST /client/v4/zones/<zone_id>/dns_records`，`proxied:false`。
4. 讀回：`curl -s 'https://cloudflare-dns.com/dns-query?name=<子網域>&type=A' -H 'accept: application/dns-json'`（TXT 同理）。
5. 回 Firebase 按 Verify；應證書簽發約數分鐘到數小時。完成後 `curl -I https://<子網域>/` 應回 200。
6. 若有 CAA 紀錄，需允許 letsencrypt.org 和 pki.goog。

## B. 由 .86 本機伺服器提供（Cloudflare Tunnel）
1. .86 上 tunnel `tkcy-86`（config `~/.cloudflared/config.yml`，launchd `org.tkcy.cloudflared-tkcy86`）。
2. 備份 config.yml（`.bak-YYYYMMDD-HHMM-<原因>`），在 `ingress:` 的 404 前加 `- hostname: <子網域>` / `service: http://127.0.0.1:<port>`。
3. `~/.local/bin/cloudflared tunnel ingress validate` → `cloudflared tunnel route dns tkcy-86 <子網域>`（自動建橙雲 CNAME）→ `launchctl kickstart -k gui/$(id -u)/org.tkcy.cloudflared-tkcy86`。
4. 從 box `curl` 確認 200。

## 收尾
- 回報：子網域、加了哪些紀錄、驗證結果（HTTP 狀態）。
- 在 /workspace/共用工作日誌/<日期>.md 追加一筆。
