---
name: vps-static-deploy
description: 把靜態 web app 部署到大陸可用的 VPS（騰訊輕量等）：選區決策、價格查證、首次開機到 Nginx 上線與 SSH 加固的完整流程。適用「在大陸架伺服器」「部署到 VPS」「騰訊雲/阿里雲輕量」類需求。
---

# VPS 靜態網站部署（大陸可用）

靜態前端 app（如 ams-source/public/* 的個人 app）要放到大陸主機時走這條流程。Firebase Hosting 部署見 devops/firebase-hosting-deploy（兩者互斥：目標不同）。

## 0. 選區決策（先講清楚再買）

| 需求 | 選擇 | 陷阱 |
|---|---|---|
| 兩岸都要快 | 理論上香港，但**先查跨境警語** | 騰訊輕量香港套餐現標「無法保障內地↔香港跨境品質」——一般線路，大陸尖峰可能丟包 |
| 大陸使用者為主 | 廣州/北京大陸區 | 台灣 ping 150-170ms 可接受；綁域名開 80/443 才需 ICP 備案（需大陸手機號），純 IP/API/非標準埠免備案 |
| App 依賴 Firebase/gstatic | 大陸區照樣被牆 | 部署前先講明：陸端只能離線 localStorage，無法登入同步 |

報價以官網即時頁為準，不要憑記憶或部落格：輕量定價頁（cloud.tencent.com/product/lighthouse）HTML 內含 JSON 價格可直接 curl 抓；活動頁（/act/pro/lighthouse）有新戶首年價。阿里雲首年特價續費暴漲（如 420→2500），騰訊相對善良。

## 1. 首次開機（使用者提供 IP＋帳密後）

1. 測連線：`sshpass -p '<密碼>' ssh -o StrictHostKeyChecking=accept-new ubuntu@<IP> 'hostname; free -h; df -h /'`（mac 有 brew sshpass）
2. `apt-get update && apt-get install -y nginx`，`systemctl enable --now nginx`
3. 打包上傳：`tar -czf /tmp/x.tar.gz -C <src> --exclude='*.test.mjs' --exclude='*browser.test*' --exclude='*.fixture.html' --exclude='prototype-*' .` → scp → 遠端解到 `/var/www/<app>`、`chown -R www-data`。**解壓警告 LIBARCHIVE.xattr 是無害的**（mac tar 的 xattr header）。
4. Nginx site conf：`listen 80 default_server`＋gzip（js/css/svg/json/manifest）＋靜態 7d 快取＋`try_files $uri $uri/ /index.html`。模板見 `templates/nginx-static-site.conf`。
5. **reload 後立刻 curl 會 404 是時序問題**，等 1-2 秒重測即可，不要急著改 conf。
6. 驗證：每個關鍵資產 `curl -w "%{http_code} %{size_download}"` 全 200；gzip 後體積應縮 60-70%。

## 2. 安全加固（金鑰通過後立刻做）

```bash
# 1) 本機有金鑰就裝上伺服器（stdin 附加，勿覆寫）
sshpass -p '<密碼>' ssh ubuntu@<IP> 'mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys' < ~/.ssh/id_ed25519.pub
# 2) 免密登入驗證 OK 才准下一步
ssh -o BatchMode=yes -o PasswordAuthentication=no ubuntu@<IP> 'echo OK'
# 3) 關密碼認證（兩處都要：sshd_config 主檔＋sshd_config.d/50-cloud-init.conf）
sudo sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
sudo sed -i 's/^PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config.d/*.conf 2>/dev/null
sudo systemctl reload ssh
# 4) ufw 只開 22/80 ＋ fail2ban
sudo ufw allow 22/tcp; sudo ufw allow 80/tcp; sudo ufw --force enable
sudo apt-get install -y fail2ban && sudo systemctl enable --now fail2ban
```

## 3. 驗收與交付

- 從使用者端實測：`ping`、首頁/app.js/最大資產的 `curl -w "%{time_total} %{speed_download}"`。2核4G/5Mbps 台灣↔廣州：首載 app.js 約 2s、2.9MB 圖約 8s（帶寬上限，非故障）。
- 交付時講明三件事：HTTP 無 HTTPS 的限制（PWA/相機要 HTTPS，解法＝域名＋免費 SSL）、依賴外部服務（Firebase）被牆的範圍、帶寬升級管道。

## 環境速查

- 現役主機與本次細節：`references/tencent-gz-habits-2026-10.md`
- 小型截圖/視覺判讀陷阱：vision_analyze 429（訂閱不含 vision 模型）→ 直接切 screenshot-forensics 本機 OCR，勿重試。
