---
name: typesafe-jev
description: 用 TypeSafe Jev（System One 決策模型）做結構化判斷：緊急度、分類、評分、意圖路由、是否重複、該不該升級等。當任務是「對一段內容做出有機率的判斷」而非生成文字時使用。API key 已設定（TYPESAFE_API_KEY in ~/.hermes/.env）。
---

# TypeSafe Jev — System One 決策模型

Jev 不是聊天模型：它吃一份 state（文字或 JSON），一次回答多個型別化問題，回傳帶機率與信心的結構化答案。適合分類、路由、評分、是非判斷；不適合生成文字或對話。**無 OpenAI chat 端點，不能掛成 Hermes provider**，只能透過 API 呼叫。

## 何時用

- 訊息／Email／文件的緊急度、情緒、意圖分類
- 意圖路由：判斷該走哪個處理流程（例如 Inbox 歸檔前的分類、LINE 訊息分流）
- 是非判斷：是否重複、是否同一人、是否需要人工處理
- 評分：滿意度、生氣程度、品質等級

## 怎麼用

用包好的腳本（零依賴，純 stdlib；key 自動從 `~/.hermes/.env` 讀）：

```bash
S=~/.hermes/skills/typesafe-jev/scripts/jev_ask.py

# 是非題（回傳 noul 機率）
python3 $S --state "客戶說系統掛了無法結帳" --noul 'urgent=這則訊息緊急嗎？'

# 選擇題（回傳 choice + 各選項機率）
python3 $S --state "我的付款失敗三天了" \
  --choice 'dept=該轉哪個團隊？|billing=付款退款|technical=錯誤中斷|sales=價格帳號'

# 評分題（回傳 score + 各等級機率）
python3 $S --state "你們到底會不會修啊！！" \
  --score 'mood=客戶多生氣？|0=冷靜|1=生氣但克制|2=暴怒'

# 一次問多題（共用一次 state 讀取，省 token）
python3 $S --state-file msg.txt --noul 'urgent=緊急嗎' --choice 'dept=...' --score 'mood=...'

# state 是 JSON 時直接傳 JSON 字串；或用 --json 傳完整請求 body（最大控制權）
python3 $S --json '{"state":{...},"model":"jev-latest","questions":{...}}'
```

腳本格式：`NAME=問題說明|選項或等級...`；choice 用 `選項=描述`（描述可省略）；score 用有序等級字串列表；noul 可加 `|true的定義|false的定義`。

## 端點與模型（2026-09-21 實測）

- `POST https://api.typesafe.ai/v1/systemone`；`GET /v1/models` 列可用模型
- `model`: `jev-latest`（目前＝jev-1.13.0）或 `jev-preview`；版本化 ID 如 `jev-1.13.0` 也可直接用
- 回傳結構：`{"model":"jev-1.13.0","answers":{...},"usage":{...}}`；noul 回 `{"noul":0.93}`，choice 回 `{"choice","confidence","probabilities"}`，score 回 `{"score","confidence","probabilities"}`
- 計價：只算輸入 token（$0.042 / Mtok），輸出免費；context 64k（state ≤32k）
- 限流會動態調整，429 時看 `retry-after`

## 陷阱

- **中文（CJK）不是主要訓練語言**：能處理但準度低於英文，正式上線前用自己的資料測過、注意 confidence 再決策。低 confidence 時設計成轉人工或轉一般 LLM。
- 問題的 key（`answers` 的鍵名）不參與推論，只是回傳對應；描述與判斷標準要寫在 `instructions` / `criteria`。
- 長問題可用物件結構拆「問題＋參照資料」，在說明中用反引號引用 state 的巢狀欄位。
- 模型不受客戶資料訓練（ZDR 企業版可另談）；敏感內容仍自行評估。
