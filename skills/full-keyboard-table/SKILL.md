---
name: full-keyboard-table
description: 將網站表單或資料表改造成全鍵盤操作表格。適用於使用者要求「全鍵盤操作」、「表格按兩下修改」、「方向鍵選格」、「Enter 編輯」、「Tab 下一欄仍編輯」、「Del 刪除列」等互動。
---

# Full Keyboard Table

當使用者說「將該表單設為全鍵盤操作」、「全鍵盤操控」、「表格可以按兩下修改」、「像試算表一樣操作」時，使用這個 skill。

## 核心互動規格

- 表格操作單位是「儲存格」。
- 滑鼠按一下儲存格：選中該格，但不進入編輯。
- 滑鼠按兩下可編輯欄位：進入該格編輯模式。
- 儲存格選中時：
  - `Enter`：若該格可編輯，進入編輯模式。
  - `ArrowLeft` / `ArrowRight`：移動到同列前後欄。
  - `ArrowUp` / `ArrowDown`：移動到同欄上一筆或下一筆。
  - `Delete`：刪除該筆資料，不再跳確認視窗，除非使用者另有指定。
  - `Enter` 在非編輯欄、操作欄或列選中狀態：在該筆後新增一筆資料。
- 編輯模式中：
  - `Enter`：儲存該格並回到選中狀態。
  - `Escape`：取消本次修改並回到選中狀態。
  - `Tab`：儲存該格，移到下一個可編輯欄，且下一格保持編輯模式。
  - `Shift+Tab` 可視需求支援移到上一個可編輯欄。

## 實作原則

- 不要把選中狀態混在瀏覽器原生 focus 之外；需要有明確 state，例如 `activeCell = { issueId, colIndex }`。
- 編輯狀態要與選中狀態分離，例如 `editingCell = { issueId, key }`。
- 每個儲存格要有穩定定位屬性：`data-row-index`、`data-col-index`、`data-issue-id`、`data-key`，並設 `tabindex="0"`。
- 可編輯欄位由欄位定義集中控管，例如 `tableColumns = [{ key, label, editable, type }]`。
- 儲存格編輯元件依欄位型別建立：
  - 短文字：`input type="text"`
  - 日期：`input type="date"`
  - 狀態或枚舉值：`select`
  - 長文字若需要 Enter 儲存，仍優先用單行 input；若必須 textarea，需另設 `Ctrl+Enter` 或明確規則。
- 表格渲染後要恢復焦點：編輯中聚焦 editor，否則聚焦 active cell。
- 新增「在該筆後」時，若資料來源沒有排序欄位，先補 `sortOrder` 或等效排序欄位，避免新增後跳到其他位置。
- `Delete` 刪除資料時要同步更新選中狀態到下一筆或上一筆，避免焦點消失。
- 若資料庫是 Firestore，刪除使用 `deleteDoc`，更新使用 `setDoc(..., { merge: true })` 或既有 repo 的更新 helper。
- 本地 fallback 也要維持同樣互動，不可只支援雲端資料。

## 交付檢查

- 點一下儲存格會出現明確選中框。
- 雙擊可編輯欄會進入編輯。
- 選中儲存格時，方向鍵能跨欄與跨列移動。
- 選中可編輯儲存格時，`Enter` 能進入編輯；編輯後 `Enter` 能儲存。
- 編輯時 `Escape` 會取消。
- 編輯時 `Tab` 會儲存並移到下一欄且仍在編輯模式。
- 選中列或操作欄時，`Enter` 能在該筆後新增資料。
- 選中任一儲存格時，`Delete` 能直接刪除該筆。
- 部署前至少跑語法檢查；若是網站，部署後用正式網址確認新版資源已發布。
