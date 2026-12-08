# Codex → Hermes 技能匯入同步

情境：使用者要求把 `~/.codex/skills` 的技能「更新到 Hermes」。兩邊部分技能同名但內容已分叉，
盲目覆蓋會毀掉 Hermes 端的適配版。以下是 2026-08-29 實作驗證過的完整程序。

## 兩邊目錄的事實

- Codex 端：`~/.codex/skills/<dir>/`，多數目錄是 symlink → `~/claw_memory/skills/<dir>`
  （GitHub repo `bibo1243/claw_memory`，權威來源）。
- Hermes 端：`~/.hermes/skills/imported/<dir>/`。這些是**分叉副本**（實體複製，非 symlink），
  部分已含 Hermes 專屬改寫（例：`imported/gog` 改為直接用 macOS keyring 既有 OAuth 的本機版；
  `imported/google-calendar` 為 Hermes 適配版）。
- Cursor 端 `~/.cursor/skills` 又是 codex 的 symlink 集（`~/.cursor/sync-codex-skills.sh` 重同步），
  不需另處理。

## 比對方法（關鍵：不要用目錄名比對）

1. **技能身分用 SKILL.md frontmatter 的 `name:` 欄位比對**，不是目錄名。目錄名常見陷阱：
   - 版號後綴：`gog-1.0.0` ↔ `imported/gog`；`tavily-search-1.0.0` ↔ `imported/tavily-search-1-0-0`
   - 底線/連字線/空格：`macOS TTS` ↔ `imported/macos-tts`；`line_local_reader` ↔ `line-local-reader`
   - 中文目錄名：`gtd實踐`
2. **內容差異**：對兩邊目錄做 tree hash（排除 `__pycache__`、`.DS_Store`）；hash 不同時，
   先比最新 mtime 判斷哪邊新，再看 diff 是實質內容還是只有 frontmatter 格式差。
   Codex 較新 ≠ 直接覆蓋——先看 Codex 獨有行是否為 Hermes 端早已改寫掉的舊內容。
3. **兩邊各有獨有內容時採合併**：取較新版為底，把另一邊獨有的規則行手動補回。
   實例：`cashflow-gatekeeper`——Codex 版多 19 行新規則（預算包轉移、富爸爸財務四表），
   Hermes 版有 1 行伙食規則獨有；取 Codex 版後 anchor 插入法補回該行。

## 匯入新技能

```python
shutil.copytree(src, dst, symlinks=False,  # dereference claw_memory symlink，複製實體
                ignore=shutil.ignore_patterns('__pycache__', '.DS_Store'))
```

- 目標放 `~/.hermes/skills/imported/<ascii-dir>/`。
- **中文／含空格／含括號的目錄名改 ASCII**：`gtd實踐`→`gtd-practice`、
  `discovery.md (GAA 規格書)`→`gaa-discovery-spec`。
- **缺 frontmatter 的一定要補** `name:` + `description:`（Hermes 靠它註冊、觸發與顯示；
  沒有 frontmatter 的 skill 不會出現在清單）。可從內文第一行標題推 name、首段推 description。
- 跳過：0-byte 的空 SKILL.md（如 `Notion Email-to-Task`、`work-log`）、根目錄無 SKILL.md 的
  套件目錄（`ui-ux-pro-max-skill-2.2.1`）、巢狀子集目錄（`skills/`，內容全是其他技能重複）。
- 同名雙份（Codex 端 `word_docx` vs `openclaw-skills-word-docx`）取較新或較完整的一份。

## 不可用 Codex 版直接覆蓋的 Hermes 適配版（已知清單）

`imported/gog`、`imported/google-calendar`、`imported/google-calendar-manager`、
`imported/aurora-hr-ops`、`imported/notion-integration`、`imported/notes-system`、
`imported/calendar-management`、`imported/admin-overtime-payroll`、
`imported/conversation-interpreter`。除非逐行 diff 確認 Codex 版是 Hermes 版的超集，
否則只把 Codex 獨有的實質新內容（新 reference 檔、新規則行）挑選補入，不整檔覆蓋。

## 驗證

- `hermes skills list`：新技能應顯示 `enabled`；**顯示名 = frontmatter name**（可用此反查
  匯入是否成功，別用目錄名 grep）。
- 技能清單在 session 啟動時載入——新匯入的技能要到下一個新 session（或 `/reload-skills`）
  才會生效，本 session 的 `<available_skills>` 不會更新。
