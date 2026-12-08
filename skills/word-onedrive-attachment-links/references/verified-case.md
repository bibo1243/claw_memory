# 2026-10-21 成功案例

來源為 Downloads 中使用者修改的 115年10月21日組織發展會議議程 e-mail 版。該來源沒有超連結，但已有 22 處 `w:numPr`。舊版議程有連結，不能拿舊版取代最新手修稿。

雲端資料夾：`115年10月21日組織發展會議_附件`。

實際發現：附件十九只在本機，雲端尚未存在。透過不覆寫的 upload_file_to_folder 上傳後，回讀確認 32455 bytes。然後建立分享連結、回讀權限，才寫入議程「附件2-1」。

議程「附件4-2」對應實際「附件十八_少年家園短中長期計畫V3（115.10.20督導附件七）.docx」。議程編號與舊附件檔名數字不同，不能直接以數字比對。

## Codex 當次實際提供的工具

以下是功能與參數參考，Claude 必須先確認自己環境的工具，不可杜撰同名工具。

- `microsoft_sharepoint_list_folder_items`：hostname、site_path、folder_path、top。
- `microsoft_sharepoint_upload_file_to_folder`：drive_id、parent_folder_id、file_name、file_uri；本次 file_uri 使用絕對本機路徑，實際支援格式依 Claude 的工具說明。
- `microsoft_sharepoint_create_sharing_link`：hostname、site_path、item_path、link_type=view、scope；分享範圍依當次授權。
- `microsoft_sharepoint_list_item_permissions`：item_url 或精確 target，回讀 link.web_url、scope、type。
- `microsoft_sharepoint_get_drive_item`：drive_id、item_id，回讀檔名與大小。

本次 hostname 為 `tkcy3300-my.sharepoint.com`，site_path 為 `/personal/gary0917_tkcy_org_tw`。ID 必須重新查詢，不能沿用本次 ID 處理其他檔案。

## 渲染的實際問題與解法

Codex 隨附的 headless LibreOffice 起初無法顯示中文字。`SAL_FONTPATH` 並未解決；另外提供 Fontconfig 設定才成功。若同一環境重現，可在暫存資料夾寫：

```xml
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <dir>/System/Library/Fonts</dir>
  <dir>/System/Library/Fonts/Supplemental</dir>
  <cachedir>/tmp/agenda-fontcache</cachedir>
  <alias><family>DFKai-SB</family><prefer><family>Heiti TC</family></prefer></alias>
</fontconfig>
```

使用 `FONTCONFIG_FILE=/絕對路徑/fonts.conf` 執行渲染器。這只設定預覽字型替代，不改 Word 本身字型。當次成功渲染兩頁；仍須每次檢查，不保證其他文件相同。

## 已完成產物

本機：`/Users/leegary/Downloads/00_115年10月21日組織發展會議議程（e-mail版，附件編號）_附件連結完成版.docx`

已上傳同一 OneDrive 附件資料夾，採不同檔名保留原檔；15 處超連結對應 14 個附件，22 處 Word 編號保留。這是當次結果，之後不得未回讀就宣稱雲端仍為最新版。
