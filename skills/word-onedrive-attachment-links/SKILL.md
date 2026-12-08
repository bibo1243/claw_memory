---
name: word-onedrive-attachment-links
description: 將 OneDrive 或 SharePoint 附件分享連結放進既有 Word 議程的附件文字，補傳雲端缺檔並回讀檢查。適用於「放入附件連結」「附件點不開」及議程附件編號改版。
---

# Word 的 OneDrive 附件連結

以使用者最新提供的 Word 為基礎，只補附件超連結，另存新檔。保留文字、真正 Word 自動大綱、圖片、座位圖、樣式與既有超連結。使用者已採「附件1-1、2-1」時，沿用該編號，不自行改回「附件一、二」。

## 先分辨三個步驟

1. 本機 OneDrive 資料夾有檔案，不代表雲端已上傳完成。
2. 雲端檔案的 `webUrl` 不等於免登入分享連結。
3. Word 文字有藍色底線，不代表已建立超連結關聯。

必須分別驗證雲端檔案、分享權限、Word 內部的 hyperlink 與 relationship。

## 操作

1. 讀取 DOCX 的 `word/document.xml` 與 `word/_rels/document.xml.rels`，列出附件文字與現有網址。依使用者提供的資料確認「議程編號 → 實際附件」對照，不能只按舊檔名數字配對。只補連結時，不擴寫議題或將進度表假當預算表。
2. 使用目前環境實際提供的 SharePoint/OneDrive 連接器，搜尋並列出指定雲端資料夾。記下實際 `drive_id`、`item_id`、父資料夾 ID、檔名與大小。工具名稱因環境而異，先探索，不假定 Codex 的工具可在 Claude 呼叫。
3. 雲端沒有的附件，使用當前授權的本機檔案上傳至已確認的資料夾；優先使用不覆寫的上傳方法。未知上傳結果先重新查詢，不重複上傳或覆寫。
4. 為正確的雲端檔案取得或建立「可檢視」分享連結。遵從使用者的分享範圍；明確要求免登入時才選 `anonymous`，不要把一次分享當成之後所有敏感附件公開的授權。已有適用分享連結時優先沿用。
5. 回讀檔案 metadata 與 sharing permissions，確認實際檔名、分享網址、scope、type。勿以手動拼接的 Documents 路徑、`file://` 或 `/Users/...` 當雲端分享連結。
6. 將附件文字轉成真正 `w:hyperlink r:id="..."`，並在 document relationships 寫入 Type 結尾為 `/hyperlink`、`TargetMode="External"`、正確 HTTPS `Target`。可使用下方腳本，僅支援一般正文的純文字 runs；遇到書籤、追蹤修訂、欄位等複雜範圍會停止，需另做精準 OOXML 修補，不能整段清空重寫。
7. 重新開啟輸出 ZIP，核對附件文字與 URL、連結數及不同附件數；檢查 numbering、媒體檔案與其他 ZIP 成員未變。渲染並看過每頁；中文字未顯示時先處理渲染器字型，不能宣稱排版已通過。
8. 若任務要求雲端新版，將完成版另存或上傳，再回讀雲端檔名、大小／版本。交付本機和雲端連結，說清楚原檔是否更新。未核准寄信時不寄送。

## 連接器缺少上傳／分享能力時

列出實際缺少的能力，不要直接說「無法做」或要求使用者重傳所有檔案。可用已授權的瀏覽器進入同一 OneDrive 資料夾完成缺失步驟；必須看見遠端檔案與複製出的分享設定。若仍卡在登入或權限，保留本機成果，列出精確未完成的附件與原因；不可宣稱連結可用。

## 文字連結腳本

`scripts/link_docx.py` 使用 Python 與 lxml（不需要 python-docx）。先建立已核對的 JSON 對照：

```json
{"附件1-1":"https://tenant.sharepoint.com/實際分享連結","附件2-1":"https://tenant.sharepoint.com/另一實際分享連結"}
```

```bash
python3 scripts/link_docx.py 最新議程.docx 已核對連結.json 完成版.docx
```

腳本不會上傳、授權或建立分享，也不會驗證遠端存取；雲端驗證須先完成。來源或輸出同名、輸出已存在、附件文字找不到、涉及既有連結或複雜 XML 時停止，以保留使用者修改。

本次案例與實際工具參數見 [references/verified-case.md](references/verified-case.md)，作為操作參考，不當作永久權限或未來附件對照。
