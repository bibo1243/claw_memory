# 現役主機：騰訊輕量・廣州（壞習慣存錢桶）

## 主機
- IP：106.55.18.124（HTTP only，2026-10-02 上線）
- 登入：`ssh ubuntu@106.55.18.124`（金鑰已裝、密碼認證已關；root 密碼當初為 `.yVCx[7D)Y53`，已不可用於 SSH）
- 規格：2核4G / 5Mbps / 60GB SSD / Ubuntu 26.04 / 年繳（2026-10 購入，65元/月檔）
- 台灣實測：ping 約 160ms

## 服務
- Nginx 1.28，site conf：`/etc/nginx/sites-available/personal-habits`（模板見 templates/nginx-static-site.conf）
- 站台根目錄：`/var/www/personal-habits`（46 檔，自 ams-source/public/personal-habits 打包，排除 *.test.mjs / fixture / prototype-*）
- 防火牆：ufw 22/80 ＋ fail2ban

## 已知限制
- App 雲端同步走 Firebase（repair-website-20251213-v2，SDK 自 www.gstatic.com）→ 大陸端無法登入同步，僅離線 localStorage
- 無 HTTPS：PWA 安裝、相機等功能受限；升級需域名＋ICP 備案（需大陸手機號）＋免費 SSL

## 更新部署流程
```bash
# 本機重新打包（排除測試檔）
tar -czf /tmp/ph.tar.gz -C "<OneDrive>/個人app/repair-website/ams-source/public/personal-habits" \
  --exclude='*.test.mjs' --exclude='*browser.test*' --exclude='*.fixture.html' \
  --exclude='planet-visual-preview.html' --exclude='prototype-balance-unlock' --exclude='vendor/three-LICENSE.txt' .
scp /tmp/ph.tar.gz ubuntu@106.55.18.124:/tmp/
ssh ubuntu@106.55.18.124 'sudo rm -rf /var/www/personal-habits/* && sudo tar -xzf /tmp/ph.tar.gz -C /var/www/personal-habits && sudo chown -R www-data:www-data /var/www/personal-habits'
curl -s -o /dev/null -w "%{http_code}\n" http://106.55.18.124/
```
（解壓時 LIBARCHIVE.xattr 警告無害）

## 選區備忘（當時決策）
- 香港輕量全線標「無法保障內地↔香港跨境品質」→ 改選廣州
- 免備案範圍：純 IP／API／非 80/443；綁域名開網站才需 ICP（大陸手機號收碼）
