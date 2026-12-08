# `financial-clarity-profile-v1` 資料契約

本格式用來在不同 Agent 間交接同一份財務快照，並讓 `scripts/finance_snapshot.py` 以相同規則重算。空白範本位於 `assets/finance-profile-template.json`；先複製再填寫，不得把個人資料寫回範本。

## 1. 通用規則

- 檔案必須是 UTF-8 JSON，頂層 `format` 固定為 `financial-clarity-profile-v1`。
- 日期使用 `YYYY-MM-DD`；日期歸屬以頂層 `time_zone` 為準。
- 金額使用 JSON 數字或十進位字串，不含幣別符號、千分位逗號或算式，例如 `12500`、`"12500.50"`。
- 比率使用小數，例如 4.5% 寫成 `0.045`。
- 金額原則上不得為負；透支、卡債與貸款以正數負債表示。退款與貸方餘額另用專用欄位，不用負支出掩蓋。
- 未知值使用 `null` 或省略，絕不可用 `0` 代替。「已確認沒有」才填 `0`。
- 所有列可選填唯一的 `id`、`status`、`source`、`confidence` 與 `notes`，用於去重與追溯；不得在 `notes` 寫密碼、完整帳號或完整卡號。
- 目前版本以一個頂層基準幣別計算。明細若有不同幣別，先保存原幣資料並提供明確換算值；沒有匯率來源與日期時不得直接混加。

### 1.1 共用選填欄位

| 欄位 | 型別 | 契約 |
|---|---|---|
| `id` | string | 檔案內唯一且穩定；更正資料時不要任意換 ID。 |
| `status` | string | 周期項目用 `active`／`inactive`；近期義務用 `planned`／`paid`／`cancelled`。 |
| `source` | string | 例如 `statement`、`payslip`、`user_confirmed`、`estimate`；不得含敏感憑證。 |
| `confidence` | string | `confirmed`、`estimated`、`unknown` 或 `confirmed_none`。 |
| `notes` | string | 簡短假設或查核提示。 |

未提供 `status` 時，週期項目視為 `active`，近期義務視為 `planned`。`inactive`、`paid` 與 `cancelled` 不進入未來計算，但保留供稽核。

## 2. 頂層欄位

| 欄位 | 型別 | 必要性與定義 |
|---|---|---|
| `format` | string | 必填；固定為 `financial-clarity-profile-v1`。 |
| `as_of` | date | 必填；所有餘額與已知交易的截止日。 |
| `currency` | string | 必填；ISO 4217 基準幣別，例如 `TWD`、`USD`。 |
| `time_zone` | string | 必填；IANA 時區，例如 `Asia/Taipei`。 |
| `jurisdiction` | string | 法律／稅務地區；至少國家，必要時加州、省、市。未知時填空字串並限制法律稅務結論。 |
| `scope` | string | `individual` 或 `household`；共同財務須先確認納入哪些人與所有權比例。 |
| `next_income` | object | 下一筆確定收入；見第 3 節。 |
| `living_cost_until_next_income` | money/null | 從 `as_of` 到下一筆確定收入前的食物、必要交通、必要醫療等最低生活費。 |
| `cash_accounts` | array | 基準日現金與帳戶存量。 |
| `monthly_income` | array | 典型月份的稅後收入流量。 |
| `monthly_expenses` | array | 典型月份的經常性經濟支出。 |
| `annual_expenses` | array | 年度或不定期費用。 |
| `credit_cards` | array | 全部信用卡已刷未付存量。 |
| `debts` | array | 信用卡以外的債務。 |
| `earmarked_funds` | array | 已存在於可用現金內、但已指定用途的子集合。 |
| `upcoming_obligations` | array | 下次收入前或指定規劃期內的非卡債必付款。 |
| `assets` | array | 現金以外的資產及其流動性。 |
| `emergency_fund` | object | 合格緊急預備金與目標。 |
| `financial_freedom` | object | 財務自由情境輸入。 |
| `goals` | array | 目標金額、期限與優先級。 |
| `completeness` | object | 各資料域是否已完整盤點；見第 14 節。 |

## 3. `next_income`

```json
{
  "date": "2030-01-05",
  "amount": "50000",
  "dependable": true
}
```

- `date`：實際預計入帳日，不是薪資計算期間。
- `amount`：預計稅後實收。
- `dependable`：只有在日期與金額足以信賴時填 `true`。獎金、佣金或尚未核准加班費通常為 `false`。

若日期、金額或可靠性未知，填 `null`，不得虛構一個收入來消除缺口。沒有可靠下一筆收入時，Agent 應改用明確的安全期間並警示，不能宣稱真正可花是精確值。

## 4. `cash_accounts`

每列至少包含：

```json
{
  "id": "cash-main",
  "name": "主要活存（末四碼可選）",
  "balance": "30000",
  "liquid": true,
  "restricted": false
}
```

- `balance`：`as_of` 當日已入帳餘額；不得加入尚未入帳收入或待報銷款。
- `liquid`：是否可在短期內使用；省略時視為 `true`。
- `restricted`：是否因法律、契約或帳戶限制不能自由提領；省略時視為 `false`。
- 真正可花只加總 `liquid != false` 且 `restricted != true` 的餘額。
- 透支餘額改列 `debts`，不要以負現金抵銷其他帳戶。

帳戶名稱只需暱稱或末四碼，不需要銀行登入、完整帳號、PIN 或 OTP。

## 5. `monthly_income`

```json
{
  "id": "income-salary",
  "name": "稅後固定薪資",
  "amount": "50000",
  "dependable": true,
  "status": "active"
}
```

- `amount` 是典型月份稅後流量。
- `dependable:true` 才進入保守的正常月可配置餘額。
- 變動收入填 `dependable:false`，可另加 `low_amount`、`mid_amount`、`high_amount` 做情境。
- 借款、報銷、退款、資產出售本金與自有帳戶轉入不得列在此陣列。

## 6. `monthly_expenses`

```json
{
  "id": "expense-food",
  "name": "基本飲食",
  "amount": "9000",
  "essential": true,
  "status": "active"
}
```

- `amount` 是典型月份的經濟支出，不是本月銀行扣款合計。
- `essential` 表示計算必要月支出與預備金時是否納入。
- 信用卡消費已按分類列入後，繳卡款不得再新增一列。
- 貸款本金與自有帳戶轉帳不列支出；利息與費用可列支出，但若已包含於別處要去重。
- 年度費用放 `annual_expenses`，不要又以月均重複放在本陣列。

## 7. `annual_expenses`

```json
{
  "id": "annual-insurance",
  "name": "年度保險費",
  "amount": "24000",
  "funded_amount": "8000",
  "due_date": "2030-04-30",
  "monthly_provision": null,
  "essential": true,
  "status": "active"
}
```

- `amount`：每一完整周期的總額；非 12 個月周期可加 `cycle_months`。
- `funded_amount`：截至 `as_of` 真正已存的專款，不能填未來打算存的金額。
- `due_date`：下一次付款到期日。
- `monthly_provision`：使用者明確指定的每月提列；為 `null` 時由腳本依剩餘金額與到期日計算。
- `essential`：是否屬於維持基本生活、工作、健康或法定責任的費用。

若 `funded_amount` 存在可用現金帳戶內，應有對應 `earmarked_funds` 餘額，讓真正可花正確扣除。到期付款時，經濟成本、專款耗用與現金流出只能各按自己的帳本記錄，不能新增第二份年度費用。

## 8. `credit_cards`

```json
{
  "id": "card-a",
  "name": "A 卡（末四碼可選）",
  "unpaid_balance": "12000",
  "minimum_payment": "1000",
  "due_date": "2030-01-12",
  "credit_balance": "0",
  "status": "active"
}
```

- `unpaid_balance`：截至 `as_of` 的全部淨未付，包括已出帳、未出帳與可合理確認待入帳，扣除已入帳付款、退款與貸方調整；不得小於 0。
- 若有溢繳，`unpaid_balance` 填 0，另填 `credit_balance`；溢繳不直接算銀行現金。
- `minimum_payment`：只表示循環或既有卡債在本月額外占用的最低現金。當期消費已在 `monthly_expenses` 且每月全額繳清時，不要把整張卡費填為月支出或額外最低還款。
- 同一張卡可另留 `statement_balance`、`unbilled_balance`、`pending_balance` 供對帳，但它們的合計不得再與 `unpaid_balance` 相加。

**硬性去重：** 卡債全額已在 `unpaid_balance` 扣除，因此 `upcoming_obligations` 不得再列這張卡的帳單、最低繳或繳卡日期。若資料來源只能提供帳單義務而無法得知全部卡債，先標示卡片資料不完整，不得兩邊都填同一金額。

## 9. `debts`

```json
{
  "id": "debt-loan-a",
  "name": "個人貸款 A",
  "type": "personal_loan",
  "balance": "300000",
  "interest_rate_apr": "0.045",
  "minimum_payment": "6000",
  "due_date": "2030-01-10",
  "past_due_amount": "0",
  "secured": false,
  "status": "active"
}
```

可再填 `rate_type`、`fees`、`promo_end_date`、`collateral`、`guarantor`、`prepayment_penalty` 與 `maturity_date`。`balance` 是剩餘負債存量；`minimum_payment` 是每月現金義務。信用卡只放 `credit_cards`，不要再放一次 `debts`。

逾期、抵押品與優惠到期等資料缺漏時，還債順位只能標為暫定。

## 10. `earmarked_funds`

```json
{
  "id": "earmark-tax",
  "name": "年度稅金專款",
  "balance": "5000",
  "purpose": "annual-tax",
  "status": "active"
}
```

- `balance` 必須是已包含於 `cash_accounts` 可用餘額中的子集合；腳本會從真正可花再扣除。
- 法律或契約上已限制、因此未進入可用現金加總的資金，不要又列入此處扣除。
- 全部專款不得超過它們實際所在的可用現金；超過時資料不一致，不能輸出精確真正可花。
- 同一筆錢不得同時屬於兩個專款。`purpose` 可對應年度費用、緊急金底線或其他目標。

`emergency_fund.current_balance` 若也要受到保護，應有等額或明確部分對應的緊急金 `earmarked_funds`；真正可花不會再直接扣一次 `current_balance`。

## 11. `upcoming_obligations`

```json
{
  "id": "obligation-rent",
  "name": "房租",
  "amount": "12000",
  "paid_amount": "0",
  "covered_amount": "2000",
  "due_date": "2030-01-03",
  "essential": true,
  "status": "planned"
}
```

- 未覆蓋額固定為 `max(amount − paid_amount − covered_amount, 0)`。
- `covered_amount` 只填已由現有專款或已確認第三方付款覆蓋的部分，不能填預期未來收入。
- 真正可花只納入 `as_of` 之後、下一筆可靠收入之前到期的 `planned` 義務；已逾期且仍應付也納入。
- `due_date:null` 表示日期未知。為避免誤判可花，預設保守納入近期義務並發出警示；補日期後再重算。
- `paid` 與 `cancelled` 不納入未來缺口，但保留原金額供稽核。
- 卡費不得放在此陣列；貸款若 `minimum_payment` 已進月最低還款，只有在近期真正可花視窗中需要扣款時才列義務，並以 `source_id` 關聯，避免在同一公式重複。

## 12. `assets`

```json
{
  "id": "asset-fund-a",
  "name": "投資資產 A",
  "value": "200000",
  "liquidity": "within_7_days",
  "eligible_emergency_fund": false,
  "recurring_net_monthly_income": "0",
  "valuation_date": "2030-01-01",
  "status": "active"
}
```

- `liquidity` 使用 `immediate`、`within_7_days`、`long_term` 或 `restricted`。
- `value` 是公允估值，不是成本；另記 `valuation_date`、`valuation_source`、`estimated_exit_cost` 與所有權比例。
- 現金帳戶不要又列為資產，否則淨值重複。
- `eligible_emergency_fund:true` 只適用可立即使用、低波動、無限制且未占作他用的資產。
- `recurring_net_monthly_income` 只填稅後、扣成本、可持續且不靠出售本金的月現金流。

## 13. `emergency_fund`、`financial_freedom` 與 `goals`

### 13.1 `emergency_fund`

| 欄位 | 定義 |
|---|---|
| `current_balance` | 目前符合緊急金資格的總額；不含信用額度、波動資產、待報銷款與其他專款。 |
| `target_months` | 使用者選擇的情境月數；未知用 `null`。 |
| `target_amount` | 使用者明確設定的金額；若有值，報告優先採此值，並同時說明與月數法差異。 |

`current_balance` 是預備金進度指標。若這筆錢同時存在 `cash_accounts`，不要在淨值重複列資產；若要禁止日常動用，再用對應 `earmarked_funds` 保護。

### 13.2 `financial_freedom`

| 欄位 | 定義 |
|---|---|
| `monthly_expense_target` | 含年度費用、稅、醫療與扶養的財務自由目標月支出。 |
| `sustainable_asset_income` | 稅後、扣費、可持續且不靠出售本金的資產月現金流。 |
| `reliable_non_investment_income` | 財務自由階段仍可依賴的稅後非投資月收入。 |
| `investable_assets` | 可投入長期提領策略的資產；不默認含自住房、緊急金或專款。 |
| `assumed_withdrawal_rate` | 情境提領率，以小數表示；不是保證。 |

缺少通膨、稅、費用、壽命、序列報酬與醫療等假設時，只能輸出目前現金流覆蓋率，不可宣告確切退休日期。

### 13.3 `goals`

每列可包含 `id`、`name`、`target_amount`、`target_date`、`priority`、`funded_amount`、`non_negotiables` 與 `status`。目標專款若已存在現金內，仍須用 `earmarked_funds` 表達，不能只填 `funded_amount`。

## 14. `completeness`

```json
{
  "cash": false,
  "next_income": false,
  "credit_cards": false,
  "earmarked_funds": false,
  "upcoming_obligations": false,
  "living_cost": false,
  "monthly_income": false,
  "monthly_expenses": false,
  "annual_expenses": false,
  "debts": false,
  "assets": false
}
```

- `true` 表示使用者已明確盤點該域，包括確認「沒有」；不是代表每個數字都很精準。
- `false` 表示尚有未問、未查或互相衝突的資料；相關結果必須標示初步或用區間。
- 可增加 `emergency_fund`、`financial_freedom`、`multi_currency` 等布林欄位；舊版讀取器應忽略不認得的額外鍵。
- 空陣列只有在對應 completeness 為 `true` 時，才能解讀為「已確認沒有」；否則是待盤點。

## 15. 決定性計算與驗證順序

讀取器依下列順序處理：

1. 驗證 `format`、基準資料、JSON 型別、非負金額與日期格式。
2. 排除 `inactive`、`paid`、`cancelled` 項目；對 `null` 金額發警示並跳過計算，不當 0。
3. 加總可立即使用現金、卡債、專款、近期未覆蓋義務與近期必要生活費。
4. 依 `references/calculation-rules.md` 計算真正可花、缺口、正常月可配置餘額、年度提列、必要月支出、淨值與財務自由率。
5. 執行去重與對帳檢查；任何重大衝突都降低信心，不得輸出「可投資精確額」。
6. 報告所有 skipped unknown、假設、警示與下一個最影響結論的問題。

最低一致性檢查：

- `sum(earmarked_funds.balance)` 不得大於可用現金。
- `annual_expenses.funded_amount` 若位於可用現金內，要能對應專款。
- 卡債不可同時出現在 `credit_cards`、`debts` 或 `upcoming_obligations`。
- 現金帳戶不可再列進 `assets`。
- 全額繳清卡片的消費與繳款不可同時列月支出。
- 多幣別未完成換算時不得合併總額。

## 16. 版本與交接

- v1 讀取器應忽略不認得的額外欄位，但不得忽略型別錯誤、負金額、重複 ID 或核心欄位衝突。
- 修改已確認數字時，更新 `as_of`、`source` 與 `confidence`；需要稽核時另存新檔，不覆寫原始帳單。
- 從其他格式匯入時，先建立欄位映射與去重紀錄，再把 `completeness` 保持為 `false`，直到使用者確認。
- 對外分享 Skill 時只分享空白範本；個人 profile 檔、帳單與輸出報告不得打包進 Skill。
