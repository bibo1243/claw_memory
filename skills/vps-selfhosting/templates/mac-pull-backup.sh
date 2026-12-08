#!/bin/bash
# Mac 端每日拉取 VPS 備份（離機副本），保留 14 天
# 由 Hermes cron 每日執行（2026-10-03 建：job ff64373af750，每日 04:00）
# 前提：Mac 已有 VPS 的 SSH 金鑰（vps-selfhosting 標準部署完成後即有）。
set -e
STAMP=$(date +%Y%m%d-%H%M)
# 注意：路徑含空格（OneDrive「(2026-6-27 下午3:16)」），DEST 必須整體帶引號；
# du/cp 等命令的引數也要各自引號——踩過 du "$DEST/..." 沒包引號炸成兩段的坑。
DEST="$HOME/Library/CloudStorage/OneDrive-TKCY (2026-6-27 下午3:16)/個人app/personal-habits-backups"
mkdir -p "$DEST"

VPS_USER=ubuntu
VPS_HOST=106.55.18.124
VPS_DIR=/opt/personal-habits-backups/hourly

LATEST_DB=$(ssh -o ConnectTimeout=15 $VPS_USER@$VPS_HOST "ls -1t $VPS_DIR/habits-*.db | head -1")
LATEST_PH=$(ssh -o ConnectTimeout=15 $VPS_USER@$VPS_HOST "ls -1t $VPS_DIR/photos-*.tar.gz | head -1")
scp -o ConnectTimeout=15 "$VPS_USER@$VPS_HOST:$LATEST_DB" "$DEST/habits-latest.db"
scp -o ConnectTimeout=15 "$VPS_USER@$VPS_HOST:$LATEST_PH" "$DEST/photos-latest.tar.gz"

cp "$DEST/habits-latest.db" "$DEST/habits-$STAMP.db"
cp "$DEST/photos-latest.tar.gz" "$DEST/photos-$STAMP.tar.gz"

ls -1t "$DEST"/habits-20*.db 2>/dev/null | tail -n +15 | xargs -r rm -f
ls -1t "$DEST"/photos-20*.tar.gz 2>/dev/null | tail -n +15 | xargs -r rm -f

DB_SIZE=$(du -sh "$DEST/habits-$STAMP.db" | cut -f1)
PH_SIZE=$(du -sh "$DEST/photos-$STAMP.tar.gz" | cut -f1)
echo "pulled: $DB_SIZE db + $PH_SIZE photos"
