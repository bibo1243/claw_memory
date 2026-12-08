---
name: foundation-schedule-leave-import
description: 已整合進 aurora-hr-ops。此 skill 僅作相容入口；基金會假表、行政組班表、班別代號矩陣與 Aurora/震旦 payload 規則已移到 aurora-hr-ops/references/foundation_schedule。
metadata:
  short-description: 已整合到 aurora-hr-ops
---

# Foundation Schedule Leave Import（相容入口）

這個入口保留是為了相容舊習慣；真正的規則與參考檔現在都在 `aurora-hr-ops` 裡。

請直接讀：

- [../aurora-hr-ops/SKILL.md](../aurora-hr-ops/SKILL.md)
- [../aurora-hr-ops/references/foundation_schedule/rules.md](../aurora-hr-ops/references/foundation_schedule/rules.md)
- [../aurora-hr-ops/references/foundation_schedule/foundation-shift-codes.md](../aurora-hr-ops/references/foundation_schedule/foundation-shift-codes.md)
- [../aurora-hr-ops/references/shift_code_prefixes_v6_20260423.md](../aurora-hr-ops/references/shift_code_prefixes_v6_20260423.md)
- [../aurora-hr-ops/references/verified_schedule_import_20260428.md](../aurora-hr-ops/references/verified_schedule_import_20260428.md)

不要在這個舊 skill 裡新增震旦規則；請改到 `aurora-hr-ops`。
