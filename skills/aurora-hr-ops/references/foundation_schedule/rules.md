# 基金會假表轉班別規則

## Google Sheet Layout

- 「基金會假表」每個日期區間通常是一個分頁，例如 `2026.4.9~5.6`。
- 上方人員列是行政組/基金會人員每日原始符號。
- 下方 duty rows 會指定每日特殊值班：
  - `兒早代理`
  - `夕值17:30~18:00`
  - `午晚值`
  - 也可能有 `少上值9~12`、`少下值14~18`、`兒上值`、`兒下值`

## 行政組核心轉換

Institution prefix for 台中市慈光基金會 is `A`, so Aurora/震旦 import codes must be `A_A1`, `A_A4`, etc. Never use legacy display names such as `基金會常日班` in import fields.

Apply rules in this order:

1. Non-working markers: preserve raw cell, do not import as work.
   - Common markers include `◎`, `〇`, `●`, `公`, `國`, `病假`, `事假`.
   - If the cell combines leave symbols and comments, preserve it unless there is a clearly higher-priority work marker like `福`.
2. 福利社班: if the source cell contains `福`, use `A6` 福利社班.
3. 兒早代理 + 午晚值 same day: use `A3` 早、午、晚班.
4. 午晚值: if the person's short name appears in the `午晚值` row for that date, use `A4` 午、晚班.
5. 兒早代理: if the person's short name appears in the `兒早代理` row for that date, use `A2` 早值班.
6. 夕值: if the person's short name appears in the `夕值17:30~18:00` row and no higher-priority special shift applies, use `A7` 夕值班.
7. Default administrative workday: if the person/date cell is blank or contains only meeting/work notes and is not a non-working marker, use `A1` 日班.
   - In Aurora/震旦 import output this must become full code `A_A1`, not `基金會常日班`.

## Administrative Special Cases

- 熊小蓮 is 早餐廚師. On workable days, use `C1` 早餐廚師, not `A1`.
- 劉春燕 is 晚餐廚師. On workable days, use `C3` 晚餐廚師, not `A1`.
- These special cases still preserve leave/public holiday markers such as `國`, `〇`, `◎`, `事假`.
- In Aurora/震旦, cook rest/leave/public holiday cells must still be based on their A_xx cook shifts:
  - 熊小蓮: `A_C1`
  - 劉春燕: `A_C3`
- Administrative rest/leave/public holiday cells must be based on `A_A1` unless another explicit work shift is required. Do not leave those cells attached to legacy `基金會常日班`.

## Short Name Mapping

Use short names in duty rows to resolve the person:

- `冠` = 李冠葦
- `錡` = 陳淑錡
- `元` = 王元鼎
- `羅` = 羅如光
- `紀` = 林紀騰
- `港` = 林港博
- `澤` = 徐銘澤
- `謝` = 謝秀桃
- `娟` = 林麗娟
- `芊` = 王芊蓉
- `鳳` = 李鳳翎
- `陸` = 陸廷瑋
- `高` = 高靜華
- `姿` = 王姿斐
- `梅` = 白梅芳

If a short name is not in this table, infer from the visible personnel rows only when obvious; otherwise flag it.

## Half-Day Codes

If the user asks to represent half-day leave precisely, use the docx code table:

- `B1` 上休 / 日班
- `B2` 上休 / 少家下午值班
- `B3` 上休 / 福利社班
- `B4` 上休 / 夕值班
- `B5` 下休 / 早班

Only apply half-day codes when the raw source clearly means half-day leave plus work. If the source is ambiguous meeting text such as `上會` or `下會`, treat it as a note, not `上休`/`下休`.

## Output Notes

- `班表代號` matrix may preserve non-working symbols for visibility.
- `震旦匯入格式` should include only work-shift rows.
- Use full import code `A_<code>` for Foundation shifts, e.g. `A_C1` for 熊小蓮 breakfast chef.
- All Foundation normal/day shifts also use full code format. 常日班/日班 imports must be `A_A1`; do not output `基金會常日班`.
- When directly updating Aurora/震旦, non-work cells are not optional: set the base A_xx shift first, then apply the rest/holiday/leave marker on top of it. This prevents leave/rest cells from retaining old base shifts.
- Add source/raw and rule-used columns for auditability.
