# Personal Tasks：照片附件上傳流程

適用於使用者要求「加到 Gaa 任務，附上照片／圖片」的情境。

## API 操作順序

1. 用 `query_tasks(view="all", search=<標題>)` 查重，避免建立同名任務。
2. 用 `create_task` 建立收件匣任務；常用欄位：`title`、`notes`、`status: "inbox"`、`priority: "normal"`、`client_mutation_id`。
3. 取得 `task_id` 後呼叫 `create_file_upload`，傳入 `task_id`、`kind: "image"`、`name`、`content_type`、`size` 與 `client_mutation_id`。
4. 從回應取得 `upload_url`、`upload_id`、`storage_path`。不要把短效 `upload_url` 寫入使用者回覆或記錄。
5. 對 `upload_url` 執行 HTTP `PUT`，請求標頭使用對應 `Content-Type`，body 為圖片檔案。
6. 呼叫 `finalize_file_upload`，傳入 `task_id`、`upload_id`、`kind`、`name`、`storage_path` 與新的 `client_mutation_id`。
7. 用 `list_task_files(task_id, include_deleted=false)` 回讀，確認附件名稱、種類與大小；必要時用 `get_task_details` 確認任務本體。

## 圖片大小處理

`kind="image"` 的上限是 102400 bytes。超過時：

- 保留完整畫面與原始比例；優先降低 JPEG quality，再按比例縮小。
- 不要裁掉使用者要保存的表格、文件或邊角資訊。
- 若壓縮後仍超過上限，改用 `kind="attachment"`（上限 20 MB）並保留原始檔；但只有在系統或使用者接受一般附件而非圖片預覽時才採用。
- 回覆可簡短說明圖片為符合附件上限而壓縮，並回報已完成回讀驗證。

## 意圖分流

「加到 Gaa 任務」與「加入行事曆」是不同操作：前者只建立 personal-tasks 任務；不要因照片內容看起來像年度行事曆，就自動新增 Google Calendar 事件。若使用者同時要求兩者，才分別執行並分開驗證。
