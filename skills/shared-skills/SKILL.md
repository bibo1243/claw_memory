---
name: shared-skills
description: 多 IDE / 多電腦協同核心：以 GitHub repo 的 skills/ 作為唯一來源，同步到各 agent 的本地技能目錄，避免 VS Code、Codex、Trae、OpenClaw 各自漂移。
---

# 共享技能 (Shared Skills)

此技能負責維護共用 skill 技能庫，並將 GitHub repo 中的 `skills/` 同步到不同 IDE / agent 的本地技能目錄。

目前的權威來源是：

- GitHub repo: `https://github.com/bibo1243/claw_memory.git`
- Canonical path: repo root 下的 `skills/`

## 核心規則

1. 不要在多個 IDE 的本地 skill 目錄各自直接手改。
2. 所有正式 skill 都先改 GitHub repo 裡的 `skills/<skill-name>/`。
3. 各 agent 只做 `pull` 後同步，或用 symlink 掛到 repo。
4. 若某個 agent 不支援 symlink，就用同步腳本覆蓋本地 skill 目錄。
5. 若某個 skill 僅屬某一平台，仍可放在同一 repo，但需在 `SKILL.md` 裡寫清楚適用平台。

## 推薦流程

### 1. 編輯

- 在 GitHub repo 的 `skills/` 內新增或修改 skill。
- skill 至少要有 `SKILL.md`；需要 UI metadata 時加 `agents/openai.yaml`。

### 2. 發布

- commit
- push 到 GitHub

### 3. 其他 agent / 其他電腦 / 雲端主機同步

- **雲端主機／新電腦一鍵掛載**（自動對接 Codex、Claude、Grok Bot、Gemini/Antigravity、OpenClaw、Cursor、Copilot）：
  ```bash
  git clone https://github.com/bibo1243/claw_memory.git ~/claw_memory
  bash ~/claw_memory/skills/shared-skills/scripts/setup_cloud_skills.sh --cron
  ```
  （若 Grok Bot 使用自訂技能路徑，可加上 `GROK_BOT_SKILLS_DIR=/path/to/bot/skills bash ...`；不支援 symlink 的容器可改加 `--copy`）
- 單一目錄手動同步：執行 `scripts/sync_git_skills.sh <target-dir>`
- 或把 agent 的 skills 目錄直接 symlink 到 repo 的 `skills/`

## 先讀這個

在操作前，先讀 [references/github-skill-library.md](references/github-skill-library.md)。

若要直接同步，請使用 [scripts/sync_git_skills.sh](scripts/sync_git_skills.sh)，不要每個 IDE 手動複製。

若要把 `~/.codex/skills` 的技能匯入/更新到 Hermes（`~/.hermes/skills/imported/`），程序不同於
上述 claw_memory 單向 pull——兩邊可能已分叉，必讀
[references/codex-to-hermes-sync.md](references/codex-to-hermes-sync.md)：以 frontmatter `name:`
（非目錄名）比對身分、保護 Hermes 端適配版不被覆蓋、分叉時採合併而非整檔覆蓋。

若問題涉及「如何檢索 skill」「某能力是否存在」「應用快速檢索還是完整掃描」，請一併參考 `../skill-discovery-policy/SKILL.md`。
