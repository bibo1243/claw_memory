# 進銷存快速路徑品質閘門

每次修改 `scripts/fast_intake.py` 或其 Firebase／Storage 行為後，都必須重新執行本頁的完整閘門。先前測試曾通過，不代表後續安全修正仍然通過；若受工具次數、時間或環境限制而無法重跑，只能回報「修改已完成但尚未驗證」，不得宣稱可正式使用。

## 適用時機與驗收保存

本頁是**程式版本變更**的驗收流程；日常建檔沿用已驗收且 SHA-256 相符的版本，不逐筆重跑本頁。每筆商品仍須做輸入驗證、去重、冪等保護及寫後回讀。已知安全缺陷、版本變動或缺少驗收證據時，不得以此規則跳過驗收。

維護完成後，保存 `references/release-validation.json`，至少包含：`validatedAt`、`scriptSha256`、`testSha256`、`tests`（命令、退出碼及摘要）、`dryRun`、`preflight`、`readback`、`independentReview`（結果與證據位置）、`liveWriteVerified`。不得保存憑證或 token。未執行的項目明記 pending；只通過 mock 不得寫成正式寫入已驗證。

首筆正式任務作為冒煙時，先保存已完成的驗收項目；該筆 commit 及回讀成功後補記 `liveWriteVerified`，再更新 allocation-model 的版本狀態。如此後續建檔可核對本版本，不再因歷史「尚未重跑」字樣反覆啟動維護。

## 1. 靜態與單元測試

```bash
cd ~/.hermes/skills/productivity/shop-suite-inventory-intake
/opt/homebrew/bin/python3.14 -m py_compile scripts/fast_intake.py scripts/test_fast_intake.py
/opt/homebrew/bin/python3.14 scripts/test_fast_intake.py
```

必要覆蓋：

- 名稱 NFKC、大小寫、全半形與空白正規化。
- 必填名稱、單位、整數數量及本機圖片存在性。
- `price`、`unitVolumeLiters` 為有限非負數；`tags` 為字串陣列。
- 同名同單位新增遭拒絕，且「名稱＋單位」確定性 ID 可封鎖跨 session 競態重複。
- `stockMode=add` 與 `stockMode=replace` 計算。
- manifest 中單筆壞資料只隔離自身，CLI 回傳部分成功與錯誤清單；非物件項目、非陣列 `images` 與非字串圖片路徑也不得中止其他正常項目。
- 更新時未指定欄位與既有圖片保留。
- 穩定 `operationId` 可由 CLI／manifest 保留；正式寫入缺少明確 ID 時在 token／網路前拒絕；同一 operation 再執行時在 upload 前直接回讀。
- 商品 write 與 operation marker 使用同一個 `documents:commit`，Firestore mutation 的 HTTP retries 為 1。
- Commit 已成功但 response 遺失時，marker 恢復成功且 `stockMode=add` 只套用一次。
- Commit 與 marker 查詢都不明，或圖片上傳後第二次 marker 查詢失敗時，不刪除可能已引用圖片，錯誤輸出保留 operation ID。
- Storage upload 使用 `ifGenerationMatch=0`；response 遺失但 object 已存在時以 metadata 恢復；metadata PATCH 失敗時保留 deterministic shared path，不自動刪除。只有明確標示為 exclusive 的引用可清理。
- 同一 operation＋相同圖片重跑得到相同 object path，即使本機檔名或副檔名不同也不變；不同 operation 路徑不同。
- 單張刪除失敗時仍清理其他路徑；每個清理都使用該 upload 的 generation／`ifGenerationMatch`，且不阻塞後續商品。
- Firestore 更新使用 `currentDocument.updateTime`；真正競態重新讀取最新庫存並只重算重試一次。
- `productId` 拒絕斜線、控制字元與非單一 segment；update 指定 ID 時名稱＋單位也必須與現有商品一致；重複 page token 立即終止。
- CLI 乾跑回傳合法 JSON 與正確回傳碼。
- 分派：`allocateOnline`／`allocateWelfare` 解析、總量守恆與保留量保護、inventory/catalog 與商品＋operation marker 同一 commit、寫後分派與上架回讀驗證。

### Mock 測試對 commit 結構的盲點

Firestore REST `documents:commit` 的 write 結構中，`currentDocument` 與 `updateMask` 必須與 `update` 平行在 write 層級；嵌進 `update` 內會被真 API 以 400 INVALID_ARGUMENT 拒絕。2026-09-11 實例：mock 測試把錯誤結構一併斷言通過、本地全綠，正式寫入才被真 API 擋下。因此凡改變 commit writes 形狀的修改，單元測試通過後必須以真實 API 做一次最小冒煙寫入（該次正式任務的首筆寫入即為冒煙），不得僅以本地 mock 全綠宣稱可用。

## 2. 無網路乾跑

使用真實快取照片，但不得接觸 Firebase：

```bash
/opt/homebrew/bin/python3.14 scripts/fast_intake.py \
  --dry-run --name '乾跑物品' --quantity 3 --unit '個' \
  --image '/absolute/path/existing-photo.jpg'
```

確認：

- `networkUsed=false`。
- 圖片路徑、數量、單位與動作正確。
- 不存在的圖片與非法欄位在任何遠端副作用前失敗。

## 3. Firebase 唯讀預檢

不得建立假商品來測權限；使用 `--preflight`：

```bash
/opt/homebrew/bin/python3.14 scripts/fast_intake.py \
  --preflight --name '唯讀預檢-不建檔' --quantity 1 --unit '個' \
  --image '/absolute/path/existing-photo.jpg'
```

再使用一個確定存在的「名稱＋單位」執行新增預檢，確認：

- 回傳碼為 `2`。
- `plans=[]`。
- error 明確指出既有商品 ID。

對既有商品執行 `action=update` 預檢，確認能取得唯一 `productId`，但不修改庫存。

## 4. 線上回讀驗證

```bash
/opt/homebrew/bin/python3.14 scripts/fast_intake.py \
  --verify-product-id '已知商品-ID'
```

確認：

- 名稱、單位、原進貨量、減少量與剩餘量可回讀。
- 所有 `imagePaths` 均有大於 0 的 size 與合理 `contentType`。

## 5. 獨立程式碼審查

涉及 Firestore／Storage 寫入、庫存語意、競態或清理行為時，讓另一個乾淨上下文審查：

- Firestore URL、collection path、commit writes、update mask 與 precondition。
- 商品與 operation marker 是否真正原子提交；mutation 是否禁止通用盲重試。
- Response 遺失、marker 存在／不存在／無法查詢三種分支是否會重複補貨或誤清圖。
- 批次單筆失敗隔離。
- 並行上傳、metadata 恢復與逐張 best-effort 清理。
- 寫入成功但回讀失敗時，不誤刪已被文件引用的圖片。
- 同一 operation 再執行是否在 upload 前停止，且 object path 是否穩定。
- 錯誤訊息不洩露 access token、Telegram 原始識別碼或憑證。

任何 high／medium 邏輯或安全問題都必須修正並從第 1 步重新驗證。

## 6. Telegram 多人／多群組路由確認

每次 Hermes Telegram gateway 升級或修改群組設定後，確認：

- `gateway/session.py::build_session_key()` 的普通群組 key 仍包含 `chat_id`，且 `group_sessions_per_user=true` 時包含 `user_id`。
- `plugins/platforms/telegram/adapter.py::_photo_batch_key()` 仍使用 session key，並在相簿訊息加入 `media_group_id`。
- 每個 pending item 在任何遠端副作用前已保存穩定 `operationId`；同一事件重試沿用，不同事件不重用。
- `platforms.telegram.extra.group_sessions_per_user` 未被設為 `false`。
- 多人建檔優先使用普通群組；論壇 topic 預設 `thread_sessions_per_user=false`，除非已明確評估並啟用 per-user thread isolation。
- 新上傳者位於 Telegram allowlist；不得為方便改成 `*` 全開。

## 7. 正式可用判定

只有以下全部成立，才能宣稱快速腳本可正式使用：

- [ ] `py_compile` 通過。
- [ ] 全部單元測試通過。
- [ ] 無網路乾跑通過。
- [ ] Firebase 唯讀預檢通過。
- [ ] 已知商品及圖片線上回讀通過。
- [ ] 最新程式碼已通過獨立審查，或明確記錄尚未審查。

## 規則層級

- Telegram 媒體包、裸數字數量、自然單位、商品 schema、Firestore collection 與圖片路徑屬於本 skill，不複製到全域 `AGENTS.md`。
- 批次隔離、先查狀態再冪等重試、回讀後才算完成等通用原則若全域已存在，不再重複增加提示文字。
- 只有當技能無法被可靠觸發時，才在 `AGENTS.md` 加一行簡短觸發規則；不得把整套專用流程貼入全域檔案。
