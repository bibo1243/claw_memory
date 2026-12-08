# HRHB008S00 請假單送簽回讀流程

## 核心區分

1. 以 HRHB008S00 建立／編輯假單。
2. 按「存檔並送出」後，系統可能只建立假單並開啟 `sign.aoacloud.com.tw/SendFlow` iframe。
3. 在 iframe 中完成最終的 `#SendFlowBtn`「送出」。
4. reload 主頁，重新查詢並核對狀態。

`SaveSend` 回傳成功、取得 `sendUrl`，或畫面顯示「存檔成功」，都不能單獨當作已送簽證據。列表若顯示 `st_send=" "`／`未送出`，代表尚未完成最後一步。

## 安全核對欄位

在按 iframe 的最後送出按鈕前，至少核對：

- 單號
- 員工姓名與部門
- 假別
- 起迄日期與時間
- 合計天數／時數
- 代理人
- 送簽類型（例如第一次送）

資料不完整、iframe 尚未載入或任一欄位不符時停止，不要猜測或按送出。

**⚠️ iframe「單據資訊」區塊本來就是空的（2026-09-12 實測）**：`SendFlow` iframe 內的「單據名稱／單據編號／填單人／核決人／簽呈狀態」即使已核決的舊單也全部空白，不可用「這些欄位空白」判定資料未載入。正確核對來源：

1. **iframe URL 參數**（最可靠）：`DocID=<單號>`、`DockindID=HRHB008`、`StartDate=YYYYMMDDHHMMSS`、`EndDate=YYYYMMDDHHMMSS`，需與標的假單的單號與起迄時間逐字吻合。
2. **iframe「條件」面板**：收件人應為簽核對象（例：行政組 陳淑錡），且不應出現申請人自己成為收件人。
3. 建議流程：點 iframe 頂部「條件」展開面板核對收件人，再回 URL 參數核對單號與時間。

**送出後的確認對話框**：iframe 的 `#SendFlowBtn` 送出後可能彈原生 `confirm()`；Playwright 預設會自動 dismiss 導致送出被取消、回讀仍是「未送出」。必須掛 `page.on("dialog", lambda d: d.accept())` 再點送出；點完後注意 iframe 內可能還有自訂 modal 的確定鈕。

**送出後立即回讀可能太早**：按完送出馬上 reload 查列表，可能仍讀到 `未送出`（寫入延遲）。若 URL 核對無誤且已按送出、當場回讀卻仍「未送出」，先掛 dialog handler 重試一次；若腳本偵測「狀態已變」而中止，下一步必須先唯讀重查確認（很可能其實已送成功，例如 `st_send='1'`「送簽中」），不可未查就再開新單。

**重新開啟未送出假單**：列表列的「編輯」按鈕是 `ng-click="editData2(row)"`，內部呼叫 `EditData(row, row.sno)` —— 必須傳**整個列物件**，傳字串單號無效。已驗證寫法：
`const row=s.vm.SearchList.find(r=>String(r.sno)==='510'); s.editData2(row);`
開啟成功以 `#MainContent_txtSno` 變成該單號為準。

## 列表查詢陷阱

- `#HolidaySearch` 只更新 HR045「我的假卡」，不是下方假單列表。
- 下方列表由 Angular controller 管理：
  `angular.element(document.getElementById('div_HR')).scope().btnSearch()`。
- 結果位於 `scope.vm.SearchList`；可用 `sno` 精確定位，再核對 `st_send`、`state_name`、`hd_tm1`、`hd_tm2`、`count_time`、`sec_name`、`agent`。
- 日期查詢輸入可能存在於隱藏表單。以 DOM 設定 `#MainContent_txtYmdStart1`、`#MainContent_txtYmdStart2` 並觸發 `input`／`change`，再呼叫 `btnSearch()`；不要因 Playwright 的可見性錯誤而改查錯誤日期。

**日期欄位生效時機陷阱（2026-09-12 實測）**：DOM 設值＋`btnSearch()` 後，第一次查詢可能仍以「本頁預設日期區間」過濾（例如只回當日，47 筆），條件要第二次查詢才真正生效。**判定基準不是筆數，而是結果內容**：確認 `SearchList` 的 `hd_tm1` 日期是否落在目標區間內；若第一筆結果仍在預設區間外，就再觸發一次 `btnSearch()` 再讀。勿因筆數「合理」就信了錯誤區間的結果。

## 成功判定

只有 reload 後的 `SearchList` 顯示成功送簽狀態（通常 `st_send="1"`／狀態文字含「送簽中」，或系統實際回傳的其他非「未送出」成功狀態），且所有日期、時段、假別、合計與代理人仍吻合，才能回覆使用者已送出。

## 建立新假單的完整已驗證流程（2026-09-12 李冠葦 9/12 特休，單號 510）

1. `ApplyBtn()` 開表單 → `DocFlowPersonDropdownList1.SetPersonSelectValue(empno)` → `#drpLeaveType`='009'（特休）→ `#txtHd_tm1`/`#txtHd_tm2` 設 `YYYY/MM/DD`（同日）→ `#MainContent_chkAllday`.checked=true（全天）→ `DateDutyclass()` 等 2 秒 → `AgentDropdownList.SetAgentSelectValue(agent)`。
2. 斷言 `#MainContent_drpHd_tm1_Hour/Minute`、`drpHd_tm2_*` 已帶出時間（如 08:00/17:30）且 `#lblTatal` 非零（全天=「1 天」）；未帶出就停。
3. `scope.SaveSend()`（可先 `btnScope.vm.setSignRule='Default'`）→ 等待 `sign.aoacloud.com.tw/SendFlow` iframe → 核對 URL 參數 → 挂 `page.on("dialog", accept)` 後按 iframe `#SendFlowBtn`。
4. 回讀：立即回讀可能仍顯示 `未送出`（寫入延遲），間隔後再查；以 `st_send='1'`／「送簽中」為準。實測 07:22 送出、07:27 回讀已「陳淑錡-已核決」。
5. 查重複：同員工＋同日＋假別的既有單（含 `未送出`）要先盤點；經理代開的單在列表上申請人與填單人可能不同人。
