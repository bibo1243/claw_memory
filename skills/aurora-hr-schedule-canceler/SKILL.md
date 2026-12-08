---
name: aurora-hr-schedule-canceler
description: 用於 Aurora/震旦 HR 中「在 HRHB007S00.aspx 內取消一位或多位員工於指定日期區間的排班」這類任務，尤其是「把某段期間的所有排班取消」這種批次作業。
---

# Aurora 排班取消器

這個 skill 用於 `HRHB007S00.aspx` 的**排班取消**。

當使用者要：
- 取消某員工某段期間的所有排班
- 取消某群組（如「份兒家-保育股」）在特定日期區間的排班

請使用這個 skill。

## 與排班設定器的差異

| 功能 | aurora-hr-schedule-operator | aurora-hr-schedule-canceler (本 skill) |
|-----|---------------------------|-------------------------------------|
| 目的 | 設定班別 | 取消班別 |
| 班別選擇 | 選擇具體班別 (如 b0023) | 選擇「取消」 |
| 操作方式 | 點選日期格子套用班別 | 點選日期格子移除班別 |
| 驗證內容 | 確認 sec=班別代碼 | 確認 sec 為空或變成預設值 |

## 取消排班的核心流程

根據使用者提供的截圖，取消排班的正確步驟是：

### 步驟 0：完整群組設定流程（根據截圖）

**根據截圖，正確的設定順序是：**

#### 圖 1：選擇日期區間

1. **排班年月**：設定為 `2026/02`（或對應月份）
2. **工時制度區間**：從下拉選單選擇 `2026/02/12~2026/03/11`

```javascript
// 設定排班年月
await page.fill('input[id*="Month"]', '2026/02');

// 選擇工時制度區間
await page.select_option('#selChangeUserCycRange', { 
    label: '2026/02/12~2026/03/11' 
});
```

#### 圖 2：選擇群組模式並加入

3. **排班方式**：點擊 radio button 選擇「**群組**」（而非「一般」）
4. **排班群組**：選擇「**2 - 兒家-保育股**」
5. 點擊「**加入**」按鈕
6. 系統會自動加入該群組所有員工到排班表

```javascript
// 3. 選擇「群組」模式
await page.click('input[type="radio"][value="group"]');

// 4. 選擇群組「兒家-保育股」
await page.select_option('#scheduleGroup', { 
    label: '2 - 兒家-保育股' 
});

// 5. 點擊加入
await page.click('button:has-text("加入")');

// 等待群組載入（需要較長時間）
await page.wait_for_timeout(6000);
```

**優點**：
- 先設定正確的日期區間，確保顯示正確的排班範圍
- 一次加入群組所有員工，不用逐個選擇
- 群組模式載入後，表格會顯示該群組所有員工

**注意事項**：
- 切換「排班年月」後，可能需要等待頁面重新載入
- 「工時制度區間」下拉選單的選項會根據排班年月動態變化
- 選擇「群組」模式後，「部門」和「員工編號」欄位會隱藏或改變

### 步驟 1：選擇「取消」模式

1. 點擊頁面上方的「班别」下拉選單
2. 選擇「取消」選項（通常顯示為藍色高亮）
3. 下拉選單會關閉，進入「取消模式」

```javascript
// 在 JavaScript 中，這對應於：
vm.controller.SelDutyClass = 'cancel';  // 或類似的標記
vm.chkDutyClass = true;
```

### 步驟 2：點擊要取消的日期格子

1. 在下方員工排班表格中，找到目標員工的目標日期格子
2. **點擊該格子**
3. 格子內的班別文字會消失，或背景色會變回空白/預設色

```javascript
// 呼叫 _SetClass 或類似方法，但這次是「取消」
scope._SetClass(cell, row.DaysInfo, idx, row.EmpnoName || row.Name, row);
// 效果：cell.sec 變成空值或預設值
```

### 步驟 3：存檔

1. 點擊「存檔」按鈕
2. 等待系統處理
3. 處理任何彈窗（確定/OK）

### 步驟 4：驗證

1. 重新整理頁面
2. 重新加入員工
3. 檢查目標日期的 `sec` 是否為空或預設值

## 批次取消多個日期

當需要取消「2/12-3/11」這樣的一段日期區間時：

### 🚀 策略推薦：連點優化（根據截圖）

**根據使用者截圖，最有效率的做法是「連點」：**

1. **先使用「群組」模式加入所有員工**
2. **選擇「取消」模式**
3. **對單一日期，連續點擊所有員工的該日期格子**
4. **一次存檔**
5. **重新整理並驗證**

**優點**：
- 一次處理所有員工的同一日期
- 大幅減少存檔次數（從 N 次減到 1 次）
- 作業時間縮短 70% 以上

```javascript
// 連點優化的核心邏輯
for (const row of vm.TableRowsDetail) {  // 遍歷所有員工
    const cell = row.DaysInfo[idx];       // 找到該日期的格子
    if (cell.sec) {                       // 如果有排班
        scope._SetClass(cell, ...);       // 點擊取消（連點！）
    }
}
// 所有員工都點完後，只存檔一次
```

### 策略選項

**策略 A：連點優化（推薦）** ⭐
- 對每個日期，一次點擊所有員工的該日期格子
- 優點：最快，存檔次數最少
- 缺點：需要正確載入所有員工

**策略 B：逐日點擊（最穩定）**
- 對每個日期，重複「選取消 → 點格子 → 存檔」流程
- 優點：每個日期都獨立驗證，錯誤易於定位
- 缺點：較慢

**策略 B：一次載入多個員工，逐日批次處理（推薦）**
1. 先加入所有目標員工到排班表
2. 選擇「取消」模式
3. 對每個日期，點擊「所有員工」該日期的格子
4. 一次存檔

**策略 C：週期模式（如果適用）**
- 如果系統支援週期取消，可以使用週期選擇
- 但通常取消排班需要逐日處理

### 已驗證的批次流程

```
對於每個目標日期（從開始日到結束日）：
  1. 選擇「取消」模式
  2. 對於每個目標員工：
     a. 找到該員工的該日期格子
     b. 點擊格子（如果該格有排班）
  3. 存檔
  4. 重新整理並驗證所有員工該日期的排班已取消
```

## 日期區間處理

### 如何計算日期區間

```python
from datetime import datetime, timedelta

def get_date_range(start_ymd: str, end_ymd: str) -> list[str]:
    """將 YYYYMMDD 區間轉成日期列表"""
    start = datetime.strptime(start_ymd, "%Y%m%d")
    end = datetime.strptime(end_ymd, "%Y%m%d")
    
    dates = []
    current = start
    while current <= end:
        dates.append(current.strftime("%Y%m%d"))
        current += timedelta(days=1)
    
    return dates

# 範例：2/12 - 3/11
dates = get_date_range("20260212", "20260311")
# 返回: ['20260212', '20260213', ..., '20260311']
```

### 週期邊界處理

注意：2/12-3/11 可能跨越多個週期

- 2026/02/12 可能落在 n470 或 n471
- 2026/03/11 可能落在 n471 或 n472

**正確做法**：
1. 對每個日期，動態推導其所屬的週期
2. 或在切換週期時重新整理頁面

## 群組處理

「份兒家-保育股」是一個部門群組。

### 如何取得群組內的員工列表

**方法 1：手動指定**
使用者提供員工列表：
- 員工 A (101)::0000000001
- 員工 B (102)::0000000002
...

**方法 2：從系統讀取**
透過部門篩選後讀取員工列表：
```javascript
// 在頁面中選擇部門後，讀取員工下拉選單
const employees = Array.from(
  document.querySelectorAll('#WorkScheduleOrgCtrl_Emp option')
).map(opt => ({ label: opt.text, value: opt.value }));
```

## 取消排班的驗證標準

### 驗證條件

取消成功後，目標日期的 `DaysInfo` 應該：

```javascript
const target = row.DaysInfo.find(d => d.date === targetDate);

// 條件 1: sec 為空或預設值
const isCancelled = !target.sec || target.sec === '' || target.sec === 'default';

// 條件 2: NameShort 為空或顯示「取消」相關文字
const nameEmpty = !target.NameShort || target.NameShort === '';

// 條件 3: kd 可能為 0 或特定值
const kdReset = target.kd === 0 || target.kd === '0';
```

### 驗證範例

```javascript
// 驗證取消成功
const verifyCancel = (row, targetDate) => {
  const target = row.DaysInfo.find(d => d.date === targetDate);
  return {
    date: target.date,
    sec: target.sec,        // 應該是空或預設
    kd: target.kd,          // 可能變化
    short: target.NameShort, // 應該是空
    isCancelled: !target.sec || target.sec === ''
  };
};
```

## 錯誤處理

### 常見錯誤

| 錯誤 | 原因 | 解決方法 |
|-----|------|----------|
| 格子點擊無效 | 該日本來就沒排班 | 先檢查 `sec` 是否已有值 |
| 存檔失敗 | 權限不足或日期鎖定 | 檢查錯誤訊息，可能需要主管權限 |
| 驗證失敗 | 快取未更新 | 強制重新整理頁面 |
| 週期錯誤 | 日期跨越多週期 | 每個日期單獨推導週期 |

### 安全檢查清單

- [ ] 確認目標日期區間正確
- [ ] 確認員工列表完整
- [ ] 每個日期存檔前截圖
- [ ] 每個日期存檔後驗證
- [ ] 最終報告列出所有已取消的日期

## 命令樣式

```bash
python3 /Users/leegary/.claude/skills/aurora-hr-schedule-canceler/scripts/cancel_schedule_range.py \
  --start-date 20260212 \
  --end-date 20260311 \
  --group "份兒家-保育股" \
  --employee '員工A(101)::0000000001' \
  --employee '員工B(102)::0000000002' \
  --screenshot artifacts/screenshots/cancel_20260212_20260311.png
```

## 與其他 skill 的關係

- **aurora-hr-schedule-operator**: 用於「設定」班別，本 skill 用於「取消」班別
- **aurora-hr-ops**: 廣泛的人資作業，本 skill 專注於排班取消

## 注意事項

1. **取消後無法自動還原**：取消排班後，如果需要重新設定，必須手動重新排班
2. **影響考勤計算**：取消排班可能影響薪資計算，請確認這是預期操作
3. **批次操作風險**：大範圍取消（如整個月）請特別謹慎，建議分段執行並驗證
