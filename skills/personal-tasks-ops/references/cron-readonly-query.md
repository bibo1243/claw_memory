# 排程報導的唯讀查詢實作要點

## 個人任務 MCP

在沒有直接 MCP namespace、但環境提供 stdio proxy 時，可用唯讀 JSON-RPC：

1. 先送 `initialize`。
2. 送 `tools/list` 確認工具名稱與 schema。
3. 以 `tools/call` 呼叫 `query_tasks`，例如 `{"view":"tomorrow","limit":100}` 或 `{"view":"all","limit":100}`。
4. 回應通常是雙層 JSON：外層 `result.content[0].text` 是字串，需再次 `json.loads`。
5. 增量篩選不可只看查詢視圖；用 `createdAt`／`updatedAt` 與上一份報導的資料截點比較，並排除 `done`、`completed`、`cancelled`。對即將到期任務再以 `schedulingV2.nextOccurrenceAt` 判斷。
6. 若 `updatedAt` 命中但可見欄位未變，呼叫 `list_task_events` 檢查事件歷史；把自動同步／資源重整與真正的內容、狀態或期限變更分開，避免把系統雜訊誤報成使用者異動。
7. 錄音筆記不一定出現在 AI Note `fileList`：也要檢查任務的 `notes` 中是否有 `recorder_audio` 匯入內容。以來源 note URL／note ID 去重，擷取「智能总结」與「待办事项」；僅對 `createdAt` 落在增量範圍內的匯入筆記報告。
8. 大結果只輸出 `id`、`title`、`status`、`createdAt`、`updatedAt`、`nextOccurrenceAt` 和截短備註；不要把附件 URL、會議密碼或個資貼進報告。測試用任務應排除，除非使用者明確詢問。

## Gmail 與日曆 CLI

- `gog gmail get` 的完整訊息旗標是 `--format=full`；不要使用不存在的 `--full`。完整訊息仍應只對粗略搜尋後的候選 thread 取用。
- Gmail 的 `after:`／`before:` 通常只有日期粒度；取得結果後必須用實際 message `internalDate` 或 header date 再與精確 cutoff 比較。
- `gog calendar events` 先列出日曆並使用確切 calendar ID。CLI 沒有 `--show-deleted` 時，已知事件在目前有效查詢中消失只能標為「疑似刪除／取消，待確認」，不可直接宣稱已取消。

## 新聞 fallback

Tavily 缺少金鑰時，可用 Google News RSS 作唯讀 fallback。保留每則的標題、來源與 `pubDate`，轉換成報告時區後再排序；只根據 feed／標題能支持的內容摘要，並標明尚未開啟全文。