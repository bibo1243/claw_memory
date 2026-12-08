---
name: aurora-hr-attendance-ops
description: >-
  Use this when / 當：處理 Aurora／震旦 HR 的考勤補登、原始 LINE／APP
  卡註銷、待簽單撤回重送、綠色通道、請假補單、跨日／多段班回填及月出勤重整。使用者要求實際修改差勤或診斷補登未生效時套用；一般排班匯入不使用本 Skill。
---
# Aurora／震旦考勤補登作業


> **Grok Bot / 共用 box 知識位置**：完整 references 與 scripts 在 `/workspace/hr-knowledge/aurora-skills-real/skills-real/aurora-hr-attendance-ops/`。 執行 live 作業前請先 Read 對應 references；勿把帳密寫入 skill。

這是高風險 live 人資作業。每次使用都要先完整閱讀 [references/attendance_workflow.md](references/attendance_workflow.md)，並以其中的完成定義、停止條件及回讀欄位為準。

## 執行入口

1. 先確認使用者授權的員工、月份、日期、卡別、時間及操作類型。
2. 使用已登入 Aurora 的可見瀏覽器工作階段；登入資訊由操作者手動輸入，不寫入 Skill、腳本、記錄或對話輸出。
3. 作業前保存當日卡片、關帳狀態、待處理單據與簽核規則順序快照。
4. 按參考檔執行精確註銷、綠色通道送單、排序還原、計算及逐筆回讀。
5. 輸出可稽核結果；只看到「送出成功」或按鈕消失，不算完成。

## Windows

在 Windows 安裝或操作時，另讀 [references/windows_environment.md](references/windows_environment.md)。若環境沒有可控制的已登入瀏覽器，僅產生人工 SOP 與核對表，不對 live 系統聲稱已完成異動。

## 敏感資料

- 不保存帳號密碼、Cookie、Token、SSO、身分證字號或完整個資。
- 不把單次授權延伸到其他員工、月份或操作類型。
- 綠色通道排序是全域設定；任何中斷都先還原排序，再回報未完成項目。
