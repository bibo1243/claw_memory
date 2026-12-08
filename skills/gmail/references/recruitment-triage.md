# Recruitment Application Email Triage (104 + direct applications)

Recurring ask: 「幫我查看這週的應徵信件」 — the 慈光基金會 mailbox (tsusinghome@gmail.com) forwards job applications to Gary's Gmail during the week; Gary wants a candidate triage to decide whom to interview. Observed live 2026-08 (社工員 + 庶務人員 openings); the ask is expected to recur weekly while postings are open.

## 1. Shortlist

```
gog gmail search '應徵 OR 履歷 newer_than:7d' --json --no-input
```

Two application sources share this query:

| Source | Subject pattern | Notes |
|---|---|---|
| 104 人力銀行 system mail | `Fwd: 104應徵履歷【職稱】姓名(行政區)` | Forwarded by the foundation mailbox; body contains the full structured resume, no attachments |
| Direct application | `Fwd: 應徵-<職稱>` from applicant's personal address | Short cover note; resume + certificates arrive as PDF attachments |

Drop keyword-adjacent noise that also matches the search: e.g. `人資組長工作週誌` weekly worklog mails.

## 2. Read each application

- `gog gmail get <thread_id> --format full --json --no-input` — decoded text is the top-level `body` (see SKILL.md pattern item 3).
- 104 template field map (labels appear inline in the body):
  - Header block: 應徵職務 → 自我推薦 → 姓名/年齡/性別 → 最高學歷 → 希望職稱 → 工作經歷(總年資) → 最近工作 → 居住地
  - 求職者希望條件: 工作性質、希望職類、希望地點、希望待遇、可上班日、上班時段
  - 工作經歷: per-job entries `*公司 職稱 起訖*` with 產業類別/職務類別/管理責任/工作內容
  - 教育背景 → 技能專長 → 認證資格 → 自傳
- Direct applications: collect `attachmentId`s by walking `message.payload.parts` for parts with a `filename`, download with `gog gmail attachment <messageId> <attachmentId> --json --no-input`, take `path` from the `{bytes, cached, path}` result, then extract text with pymupdf (`fitz`). 制式履歷表 PDFs carry 學歷／考試及格證書（證照）／工作經歷／簡要自述 in table form; certificate numbers like `社工字第…號` are proof of professional licenses (社工師).

## 3. Deliverable shape (used successfully 2026-08, no corrections)

- Group by 職缺 — one Markdown table per open role, one row per candidate:
  **應徵者**(name/age/sex) | **條件**(education + licenses) | **重點經歷** | **評估**(fit judgment, ⭐ for priority interview).
- Close with a short 建議 ranking interview order (優先約 X，Y 備取 / 第三順位).
- Flag discrepancies between the 自我推薦 claim and the structured resume → note 「面試時可確認」.
- Include name/age/district only; do not reproduce phone numbers, emails, or full addresses in the triage output — 104 terms restrict redistribution, and triage output is for internal hiring decisions.
- Practical fit signals to weigh: 可上班日 (待業中 = immediate start vs 仍在職), 希望職稱/職類 alignment with the posted role (mismatch = motivation risk), commute district vs worksite, license 社工師 for social-worker roles, tenure stability per past job.
