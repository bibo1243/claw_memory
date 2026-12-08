#!/usr/bin/env bash
# 一鍵在雲端主機（或新電腦）部署並掛載共用 Skill 庫
# 支援：Codex CLI、Claude CLI、Grok Bot、Gemini / Antigravity、OpenClaw、Cursor、Copilot
set -euo pipefail

REPO_URL="${CLAW_MEMORY_REPO_URL:-https://github.com/bibo1243/claw_memory.git}"
REPO_DIR="${CLAW_MEMORY_DIR:-$HOME/claw_memory}"
INSTALL_CRON=0
USE_COPY=0

for arg in "$@"; do
  case "$arg" in
    --cron) INSTALL_CRON=1 ;;
    --copy) USE_COPY=1 ;;
    -h|--help)
      echo "Usage: $0 [--cron] [--copy]"
      echo "  --cron   每 10 分鐘自動執行 git pull --ff-only 同步最新 skill"
      echo "  --copy   不支援 symlink 的容器環境改用 rsync 同步"
      exit 0
      ;;
  esac
done

if [ ! -d "$REPO_DIR/.git" ]; then
  echo "[1/3] Cloning $REPO_URL -> $REPO_DIR ..."
  git clone "$REPO_URL" "$REPO_DIR"
else
  echo "[1/3] Updating $REPO_DIR ..."
  git -C "$REPO_DIR" pull --ff-only
fi

CANONICAL_SKILLS="$REPO_DIR/skills"
BACKUP_TS="$(date +%Y%m%d_%H%M%S)"
BACKUP_BASE="$HOME/.skills_backup_$BACKUP_TS"

# 各 Agent / Bot 的預設技能路徑（可透過 GROK_BOT_SKILLS_DIR 額外指定自訂 Bot 路徑）
TARGETS=(
  "$HOME/.codex/skills"
  "$HOME/.claude/skills"
  "$HOME/.grok/skills"
  "$HOME/.agents/skills"
  "$HOME/.gemini/config/skills"
  "$HOME/.openclaw/skills"
  "$HOME/.cursor/skills"
  "$HOME/.copilot/skills"
)

if [ -n "${GROK_BOT_SKILLS_DIR:-}" ]; then
  TARGETS+=("$GROK_BOT_SKILLS_DIR")
fi

echo "[2/3] Linking agent skill directories -> $CANONICAL_SKILLS ..."
for target in "${TARGETS[@]}"; do
  parent="$(dirname "$target")"
  mkdir -p "$parent"

  # 保留 Codex .system 內建目錄
  if [ -d "$target/.system" ] && [ ! -d "$CANONICAL_SKILLS/.system" ]; then
    cp -R "$target/.system" "$CANONICAL_SKILLS/.system"
  fi

  if [ "$USE_COPY" -eq 1 ]; then
    "$CANONICAL_SKILLS/shared-skills/scripts/sync_git_skills.sh" "$target"
  else
    if [ -e "$target" ] && [ ! -L "$target" ]; then
      mkdir -p "$BACKUP_BASE"
      mv "$target" "$BACKUP_BASE/$(basename "$parent")_skills"
      echo "  Backed up existing $target -> $BACKUP_BASE/$(basename "$parent")_skills"
    fi
    ln -sfn "$CANONICAL_SKILLS" "$target"
    echo "  Linked: $target -> $CANONICAL_SKILLS"
  fi
done

if [ "$INSTALL_CRON" -eq 1 ]; then
  echo "[3/3] Installing 10-minute auto-sync cron job ..."
  CRON_CMD="*/10 * * * * git -C \"$REPO_DIR\" pull --ff-only >/dev/null 2>&1"
  ( crontab -l 2>/dev/null | grep -Fv "$REPO_DIR" || true; echo "$CRON_CMD" ) | crontab -
  echo "  Cron installed: $CRON_CMD"
else
  echo "[3/3] Done (pass --cron to enable 10-minute auto-pull)."
fi
