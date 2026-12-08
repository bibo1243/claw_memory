# 取消排班快速參考

## 一頁精華

### 核心步驟（3步）

```
1. 選「取消」模式 → 2. 點日期格子 → 3. 存檔
```

### 關鍵程式碼

```javascript
// 1. 設定取消模式
vm.controller.SelDutyClass = '';  // 空值 = 取消
vm.chkDutyClass = true;

// 2. 點擊格子
scope._SetClass(cell, row.DaysInfo, idx, row.EmpnoName || row.Name, row);

// 3. 驗證結果
const isCancelled = !cell.sec || cell.sec === '';
```

### 常見日期索引（2026年4月）

| 日期 | 星期 | 欄位索引 |
|-----|------|---------|
| 4/1 | 三 | 5 |
| 4/6 | 一 | 10 |
| 4/7 | 二 | 11 |
| 4/8 | 三 | 12 |

### 執行命令範例

```bash
python3 cancel_schedule_range.py \
    --start-date 20260212 \
    --end-date 20260311 \
    --employee '李冠葦(101)::0000000005' \
    --employee '陳淑錡(102)::0000000001' \
    --group '份兒家-保育股' \
    --screenshot artifacts/screenshots/cancel_result.png
```

## 常見錯誤速查

| 問題 | 原因 | 解法 |
|-----|------|------|
| 格子點了沒反應 | 本來就沒排班 | 先檢查 `cell.sec` |
| 存檔後仍存在 | 快取未更新 | 強制重新整理 |
| 找不到日期 | 週期錯誤 | 動態推導週期 |
| 驗證失敗 | 存檔未成功 | 檢查錯誤訊息 |

## 驗證條件

```javascript
// 取消成功條件
cell.sec === '' || cell.sec === undefined
```
