#!/bin/bash
# VPS 每小時資料備份（SQLite + 照片），帶時間戳，輪換保留 48 份
# 2026-10-03 在 personal-habits（騰訊輕量廣州）實測通過。新 app 複製後改三個路徑即可。
# cron: 0 * * * * /usr/local/bin/hourly-backup.sh >> /opt/<app>-backups/backup.log 2>&1
set -e
STAMP=$(date +%Y%m%d-%H%M)
HOURLY_DIR=/opt/personal-habits-backups/hourly
mkdir -p "$HOURLY_DIR"
cd /opt/personal-habits-server

# SQLite 線上安全備份：better-sqlite3 readonly + db.backup()（正確處理 WAL，比 cp 主檔安全）
# 注意：不要 sudo -u www-data 跑——www-data 對 backup 目錄無寫權限會 SQLITE_CANTOPEN；
# 改成 ubuntu 跑 readonly 開啟 + ubuntu 可寫的備份目錄（chown ubuntu /opt/<app>-backups）。
node -e "
import('better-sqlite3').then(({default: Database}) => {
  const db = new Database('/opt/personal-habits-server/data/habits.db', { readonly: true });
  db.backup('$HOURLY_DIR/habits-$STAMP.db').then(() => { db.close(); console.log('db ok'); });
});"
sleep 2

# 照片打包（root 擁有的來源用 sudo tar）
sudo tar -czf "$HOURLY_DIR/photos-$STAMP.tar.gz" -C /opt/personal-habits-server/data photos

# 完整性驗證：備份檔必須能開且 integrity ok（apt-get install sqlite3）
sqlite3 "$HOURLY_DIR/habits-$STAMP.db" "PRAGMA integrity_check;" | grep -q ok

# 輪換保留最近 48 份（小時級 ≈ 兩天歷史）
ls -1t "$HOURLY_DIR"/habits-*.db 2>/dev/null | tail -n +49 | xargs -r rm -f
ls -1t "$HOURLY_DIR"/photos-*.tar.gz 2>/dev/null | tail -n +49 | xargs -r rm -f

echo "$STAMP ok: $(du -sh $HOURLY_DIR/habits-$STAMP.db | cut -f1) db + $(du -sh $HOURLY_DIR/photos-$STAMP.tar.gz | cut -f1) photos" >> /opt/personal-habits-backups/backup.log
