# Gmail 附件型工作報導探測

適用於增量工作／生活報導中，郵件正文為空但附件可能包含實際內容的情況。

## 可重跑流程

1. 先以 Gmail 搜尋取得候選 thread/message ID，並以實際 RFC3339 `Date` header 過濾增量窗口。
2. 對候選訊息使用 `gog gmail get <message-id> --format full --json --no-input`。
3. 不要只看解碼後的頂層 `body`；遞迴檢查 `message.payload.parts[]`，找出 `filename`、`mimeType` 及 `body.attachmentId`。
4. 以 `gog gmail attachment <message-id> <attachment-id> --out <temporary-path> --no-input` 下載附件。
5. 下載成功不等於已讀取內容。依檔案類型執行實際擷取：DOCX 可用 `textutil -convert txt -stdout`；PDF 使用 PDF 文字擷取工具；XLS/XLSX 先確認是否加密，再決定是否可讀取。
6. 只摘要與工作決策、進度、風險及待辦有關的最小必要內容；不要在報導中重現履歷電話、私人信箱、住址、附件連結、密碼或完整表格。
7. 若履歷或附件聲明禁止第三方 AI 分析／儲存，僅保留候選人、職務、地區、概略經驗、可到職時間及「需人工審閱」等最低必要資訊。

## 報告證據界線

- `body` 為空但存在 DOCX 附件時，應明確以附件內容為摘要來源。
- 只有下載成功、但文字擷取失敗時，報告檔名／可用性，並標示內容審閱尚未完成。
- 不要以主旨、檔名或郵件摘要推測附件內文。
