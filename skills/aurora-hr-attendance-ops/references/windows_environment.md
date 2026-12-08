# Windows 操作環境

## 必要條件

- Windows 10／11。
- Codex 或同等可載入本機 Skill 的工具。
- Chrome 或 Edge，並由操作者自行登入 Aurora／震旦 HR。
- 可控制目前瀏覽器分頁的瀏覽器工具。沒有瀏覽器控制能力時，本 Skill 只能產生人工操作 SOP 與核對表。

## 路徑

安裝腳本預設將 Skill 複製到：

```text
%USERPROFILE%\.codex\skills\aurora-hr-attendance-ops
```

若同事的工具使用 `%USERPROFILE%\.agents\skills`，可執行：

```powershell
.\install.ps1 -Target Agents
```

## 登入與瀏覽器

1. 先在 Chrome／Edge 手動登入 Aurora。
2. 保留目標分頁並確認可以人工查詢員工資料。
3. 再讓代理操作該已登入分頁。
4. 登入逾時或跳回登入頁時，停止異動，讓操作者重新登入。

不要把帳密放入 Skill、批次檔、PowerShell 歷史、環境變數或工作紀錄。不要將 Cookie、Token 或 SSO 值複製到另一台電腦。

## Windows 差異

- 不使用任何 `/Users/...`、macOS Keychain、AppleScript 或 `.command`／`.sh` 路徑。
- 截圖與稽核檔存到操作者指定的 Windows 工作資料夾。
- 使用可見頁面文字、欄位及按鈕定位；系統改版後先做唯讀查詢，再恢復批次異動。
- PowerShell 預設不允許腳本時，可在目前視窗暫時執行 `Set-ExecutionPolicy -Scope Process Bypass`，不修改整台電腦的永久原則。
