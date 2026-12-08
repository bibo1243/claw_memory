# 遠端寫入與回讀的 REST 細節（商品／分派共用）

## Firestore documents:commit

- 一個 commit 內的 writes 陣列**全部或全部不套用**（原子）。寫入順序：商品 → inventory → catalog → operations marker。
- 每筆 write 的 `update`、`updateMask` 與 `currentDocument` 位於**同一 write 層級**；後兩者不得嵌入 `update`：

```json
{
  "update": {
    "name": "projects/<p>/databases/(default)/documents/<path>",
    "fields": {"stock": {"integerValue": "100"}}
  },
  "updateMask": {"fieldPaths": ["stock"]},
  "currentDocument": {"updateTime": "..."}
}
```

- create：`currentDocument: {"exists": false}`、不用 updateMask。
- update：`updateMask` 只列本次欄位 + `currentDocument: {"updateTime": <讀到的>}`（樂觀鎖）。
- catalog 投影用 set 語意（不帶 updateMask / precondition），與 Function 的 `tx.set` 一致。
- HTTP `retries=1`：mutation 禁止通用盲重試；commit 回應遺失時用 operation marker 的 `requestFingerprint` 判定是否為同一來源事件。

## 常見回應

- 文件不存在：HTTP 404 `NOT_FOUND`（GET 要當成合法分支處理）。
- 樂觀鎖失敗：HTTP 400/409/412 + `FAILED_PRECONDITION` 或 `ABORTED` → 重讀後只能重試一次。
- commit 失敗是整批失敗：任一 write 的 precondition 不成立，商品與 marker 都不會存在。

## 品質閘門的 mock 慣例

`request_json` 的 mock 必須區分 GET（`body is None`）與 POST：
- marker GET 要模擬 404（`raise RemoteError(404, ...)`）才會走到 commit 分支；回 `{}` 會被當成「已套用」。
- commit capture 斷言：`writes[i]["update"]["name"]`；`writes[i]["currentDocument"]` 與 `writes[i]["updateMask"]` 均位於 write 層級，不在 `update` 內。
- marker 成功／回應遺失的 mock 必須帶正確 `requestFingerprint`；缺少或不符時必須拒絕把請求誤報為已套用。
- 一個 write 物件只允許一個 `currentDocument`／`updateMask`；多個 write 不能共用同一文件＋condition 互相矛盾。

## 真實資料抽樣（2026-09-09/11）

- catalog 實際欄位：`published`、`unit`、`price`、`available`、`imageUrl`、`updatedAt`（timestampValue）。
- 口罩商品 `口罩-8fa4eab6d37f`（100 個、$1）：inventory 與 catalog **不存在**＝分派從未執行。
