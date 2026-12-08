---
name: Personal App Archive Classifier
description: 當使用者要整理、歸類、搬離 `/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app` 或其 `Inbox` 的散檔，且明確希望不要再放在個人app或Inbox底下時使用。此技能會把低風險文件歸檔到 OneDrive 同層既有資料夾，並保留程式專案、設定檔與可能被腳本引用的檔案。
---

# Personal App Archive Classifier

## 使用情境

當 Gary 說「這些檔案怎麼歸類」、「不要放在個人app或Inbox」、「用歸檔skill整理」、「把個人app散檔歸檔」時，使用本技能。

本技能與 `Inbox Organizer` 不同：`Inbox Organizer` 預設整理到 `個人app/個人資料夾`；本技能的目標是把資料搬出 `個人app` 與 `Inbox`，改放到 OneDrive 同層正式區域。

## 固定路徑

- 個人app：`/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app`
- Inbox：`/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/Inbox`
- OneDrive 同層根目錄：`/Users/leegary/Library/CloudStorage/OneDrive-TKCY`

## 原則

1. 先掃描 `個人app` 根目錄與 `Inbox`，分成「可歸檔」、「需保留」、「需確認」三類。
2. 不刪除檔案，不覆寫既有檔案。若目的地同名，先改名或建立日期子資料夾。
3. 搬移前列出來源與目的地計畫，取得 Gary 明確同意後才執行。
4. 程式專案、腳本、虛擬環境、設定檔、憑證、log 或可能被 automation 引用的檔案，預設保留在原位。
5. 對資料夾比檔案更保守：若資料夾看起來像專案、網站、工具、同步資料庫或程式工作區，先不要搬。

## 優先保留在個人app的項目

- 專案或網站：`MoneyTracker*`、`meeting-recorder-web`、`speech-transcriber-web`、`Star-Office-UI`、`personal-file-explorer`、`4d-workflow-web`
- 工具與設定：`scripts`、`tools`、`spec`、`.venv`、`.vscode`、`.mcp.json`、`.claude.json`、`CLAUDE.md`
- 程式碼與自動化腳本：`*.py`、`*.sh`、`*.scpt`、`*.command`
- 憑證與金鑰：`*.crt`、`*.key`
- 暫時不確定用途的資料夾：先列入「需確認」，不要直接搬。

## 歸檔目的地對照

- 工作日誌：`../文件/工作日誌/{YYYY}/`
  - 例：`2026-03-01_WorkLog_Draft.md`
- 會議紀錄：`../會議/{會議系列}/{YYYYMMDD_場次}/`，或既有 `../單位主管會議紀錄/`
  - 例：單位主管會議、組織發展會議、行政組會議、董事會
- 員工手冊與制度辦法：`../員工手冊/`
  - 例：宿舍管理辦法、員工申訴辦法、員工支持團體訓練計畫
- HR、勞檢、震旦與人資系統：`../封存/HR與勞檢資料/`
  - 例：震旦雲HR操作指南、勞檢公文、加班申請說明、人資系統整備資料
- 論文與研究資料：`../論文/`
  - 例：安置機構、心理諮商、課輔志工相關文獻
- 閱讀材料與書籍：`../筆記本/閱讀資料/`
  - 例：`只管去做.epub`、`只管去做_全文.txt`、`小強升職記_鄒小強.pdf`
- 技能包與排錯紀錄：`../封存/技能包與排錯紀錄/`
  - 例：`*-skills*.zip`、`OpenClaw_*排錯*.md`
- OCR、測試輸出與暫存：`../封存/個人app散檔整理_{YYYYMMDD}/暫存輸出/`
  - 例：`ocr_input.tiff`、`ocr_output.txt`、`test_ocr.png`、`out.txt`、`screenlog.0`
- 捐贈、物資與專案資料：`../封存/專案資料/{專案名}/`，若已有同層專案資料夾則使用既有資料夾。

## 執行流程

1. 用 `find` 或 `rg --files` 掃描 `個人app` 根目錄與 `Inbox`，不要遞迴太深，除非使用者要求整理子資料夾。
2. 依上方規則產生歸檔計畫，格式為：
   - `來源 -> 目的地`
3. 明確標示「不搬」清單，尤其是程式專案、腳本、設定檔與憑證。
4. 詢問 Gary 是否同意執行。
5. 同意後用 `mkdir -p` 建立目的地，用 `mv -n` 或先檢查同名檔再移動，避免覆寫。
6. 搬完後用 `find` 驗證來源已清空或已移除指定項目，回報實際移動結果與保留項目。

## 回報格式

簡短回報三段：

- 已移動：列出目的地與主要檔案數。
- 保留未動：列出原因，例如專案、腳本、設定、憑證。
- 需確認：列出用途不明或可能牽涉工作流的資料夾。
