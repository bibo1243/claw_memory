# Get筆記（得到大腦）OpenAPI — 整合知識庫

來源：官方文件 doc.biji.com、getnote-cli 原始碼（github.com/iswalle/getnote-cli）、
2026-08-26 實測。已驗證可用於純前端（CORS 全開）。

## 端點總表

Base: `https://openapi.biji.com`，全部需帶兩個 header：
`Authorization: Bearer <APIKey>` ＋ `X-Client-ID: <cli_開頭的ID>`

| 功能 | 方法與路徑 | 備註 |
|---|---|---|
| 筆記列表 | GET `/open/api/v1/resource/note/list?limit=&cursor=` | 由新到舊；回 `has_more`＋推薦用 `cursor`（字串雪花ID）翻頁 |
| 筆記詳情 | GET `/open/api/v1/resource/note/detail?id=` | 含 content/audio/timeline/attachments |
| 語意搜尋(召回) | POST `/open/api/v1/resource/recall` body `{query, top_k}` | 回 `data.results[]`：note_id/title/content片段/created_at/score |
| 配額查詢 | GET `/open/api/v1/resource/rate-limit/quota` | `data.read.daily = {limit, used, remaining, reset_at}`；實測每日讀取 20000 |
| 知識庫搜索 | POST `https://open-api.biji.com/getnote/openapi/knowledge/search` | 另一組 API、另一種 key（知識庫網頁版「API設置」），只有搜索/召回，**無筆記列表** |

## 限流

- 每秒 2 次（QPS）＋每日額度。超過 QPS 回 HTTP 429。
- 官方 CLI 用指數退避（1s→2s→4s）重試 429。
- 前端策略：多把金鑰輪替 → 全部冷卻才顯示倒數條＋手動重試按鈕；
  排隊（await until idle）而非丟棄使用者的動作。

## 資料欄位語義

- `note.content`：AI 總結 markdown（錄音筆記是摘要不是原文）
- `note.audio.original`：逐字稿原文（`🟢 说话人1 [00:00:05]…` 格式）
- `note.web_page.content`：連結筆記的網頁全文
- `created_at`: `"YYYY-MM-DD HH:mm:ss"` 字串
- `note_type`：`recorder_audio` / `meeting` / `classroom_audio` / `plain_text` / `link` / `img_text`
- 列表端點可能省略 audio/web_page —— 需要「完整內容」時逐筆打 detail 補抓
- recall 對同一篇會回多個片段 → 按 note_id 去重

## 金鑰取得

1. getnote CLI：`npm i -g @getnote/cli && getnote auth login`（會員限定）
   → `~/.getnote/config.json` 有 `{api_key: gk_live_…, client_id: cli_…}`
2. 知識庫網頁版 biji.com/subject 頂部「API 設置」（那是知識庫搜索用的另一組）

## 已建 App

`repair-website/ams-source/public/getnote-browser/`：
萬年曆筆數泡泡、橡皮筋範圍選擇、批次合併匯出 MD、多金鑰輪替、限流倒數條、
精準搜尋（recall 候選 → 本地關鍵字過濾）＋ `<mark>` 高亮＋命中導覽（‹n/N›）、
文內搜尋、日期貼紙、工作階段快取（dayCache/rangeCache，重整才清）。
OpenCC（opencc-js CDN full.min.js）做繁↔簡：查詢繁轉簡送 API、比對兩式都標。
