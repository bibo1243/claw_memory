# Codex 長任務管理 Skill

這個 Skill 用來管理大型、多階段 Codex 開發任務，降低：

- 反覆壓縮上下文
- 壓縮後重讀同一批檔案
- 全專案掃描與超長終端輸出
- 任務範圍持續擴張
- Session 交接後遺失重要決策

## 安裝

### 全域安裝

將整個 `codex-long-task-manager` 資料夾放到：

```text
~/.agents/skills/codex-long-task-manager/
```

### 專案安裝

將整個資料夾放到專案根目錄：

```text
你的專案/.agents/skills/codex-long-task-manager/
```

Codex 通常會自動偵測 Skill 變更；若未出現，請重新啟動 Codex。

## 使用

在 Codex CLI 或 IDE Extension 輸入：

```text
$codex-long-task-manager
```

也可以直接說：

```text
使用 $codex-long-task-manager 管理這個大型任務。
```

## 建議提示詞

```text
使用 $codex-long-task-manager 處理以下需求：

目標：
[填入需求]

不處理：
[填入排除範圍]

驗收標準：
[填入完成條件]
```

## 檔案內容

- `SKILL.md`：主要工作流程與規則
- `agents/openai.yaml`：Codex 顯示資訊與啟用政策
- `assets/TASK_PLAN.template.md`：任務計畫模板
- `assets/HANDOFF.template.md`：Session 交接模板
