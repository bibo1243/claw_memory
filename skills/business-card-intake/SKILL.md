---
name: business-card-intake
description: "Use when the user sends a business card photo on Telegram, or asks to create/read/update/delete/search/group 名片 in Firebase. Supports OCR intake, same-company grouping, and full CRUD via scripts."
version: 1.3.0
author: Hermes Agent
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [business-card, firebase, telegram, OCR, NPO, CRM, company-group]
    related_skills: [ocr-and-documents]
---

# Business Card Intake (Firebase)

Telegram 名片圖 → 結構化欄位 → 同公司歸類偵測 → 問資源介紹 → 確認後寫入 Firebase。

## When to Use

- User sends a 名片 / business card image on Telegram
- User says「存名片」「辨識名片」「加到名片資料庫」
- User wants to **group / 歸類同一家公司** 的多張名片
- User wants to **新增／查詢／修改／刪除**名片（CRUD）
- User wants to update NPO resource categories for cards

Don't use for: internal HR employees directory, Google Contacts sync, or building a web UI.

Web UI CRUD is also available at `/business-cards/` (same Firebase collections).

> 詳細 fallback 工具鏈（zbar/tesseract/magick 參數與驗證規則）見 `references/qr-ocr-fallback.md`。

## Auth / Runtime

Scripts live in this skill and use the skill venv:

```bash
PY="$HOME/.hermes/skills/productivity/business-card-intake/.venv/bin/python"
SCRIPTS="$HOME/.hermes/skills/productivity/business-card-intake/scripts"
```

Credentials (first match wins):

1. `BUSINESS_CARDS_SERVICE_ACCOUNT_JSON` or `GOOGLE_APPLICATION_CREDENTIALS`
2. Else `gcloud auth print-access-token` (current Mac login)

Config in `~/.hermes/.env`:

- `BUSINESS_CARDS_FIREBASE_PROJECT=repair-website-20251213-v2`
- `BUSINESS_CARDS_STORAGE_BUCKET=repair-website-20251213-v2.firebasestorage.app`
- `BUSINESS_CARDS_OWNER_UID=` (optional Firebase Auth uid for future UI ownership)

## Mandatory Flow (do not skip)

1. **Detect card image** from Telegram media path / user upload.
2. **OCR / vision extract** into the schema in `references/schema.md`. If the vision model is unavailable, use the local zbar/tesseract pipeline (see **Local QR + OCR fallback** below).
3. **Suggest `category`** from fixed NPO list (read settings if needed):
   - 贊助商／企業
   - 政府／公部門
   - 社福／NPO 同業
   - 醫療／專業人士
   - 志工／個人
   - 媒體／公關
   - 其他
4. **Suggest short `resourceType`** (e.g. 場地 / 物資 / 專業諮詢 / 募款 / 人脈轉介).
5. **Same-company check (required when `organization` is present)**  
   Run:

   ```bash
   "$PY" "$SCRIPTS/find_company_matches.py" --organization "公司全名"
   ```

   - If `matchCount > 0`: list matched people (name / title) and ask:  
     「資料庫已有同一家公司的 N 張名片，要歸在同一公司群組嗎？」（預設：要）
   - If user says yes / 預設：save with grouping (`save_card.py` default)  
   - If user says no：`save_card.py --no-group-with-company`
   - If user names an existing group id：`save_card.py --company-group-id <id>`
6. **Ask the user** for `resourceIntro`（這份資源的介紹）. Also ask them to correct wrong OCR fields.
7. **Wait for explicit confirmation** before writing. Completion criterion: user clearly says save/確認/OK with final intro text + company-group choice.
8. **Write JSON tempfile** then run `save_card.py` with image.
9. **Reply** with saved `id`, `companyGroupId`, category, name, organization, sibling count if grouped, and that image ≤100KB.

## OCR fallback (when vision_analyze 429s)

vision_analyze often fails with GLM-5V plan errors. Use macOS Vision instead (much better zh-Hant than tesseract):

```bash
/opt/homebrew/bin/python3.14  # needs pyobjc-framework-Vision (pip --break-system-packages, installed 2026-08-23)
# VNRecognizeTextRequest, languages ['zh-Hant','en-US'], RecognitionLevel Accurate
```

**Working pyobjc recipe (verified 2026-11-23, python3.14)** — the `NSImage.bitmapImageRepUsingNSImageRep_` and `CGImageCreate`+`kCGBitmapByteDefault` variants throw on pyobjc. Use `Foundation.NSURL` to load the CGImage and `obs.text()` to read the line (NOT `obs.topLevelLine().string()` — that method does not exist on `VNRecognizedTextObservation` in pyobjc):

```python
from Foundation import NSURL
import Vision, Quartz
url = NSURL.fileURLWithPath_('/path/to/card.jpg')
src = Quartz.CGImageSourceCreateWithURL(url, None)
cgimg = Quartz.CGImageSourceCreateImageAtIndex(src, 0, None)   # CGImage loaded OK
req = Vision.VNRecognizeTextRequest.alloc().init()
req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
req.setRecognitionLanguages_(['zh-Hant', 'zh-Hans', 'en-US'])
req.setUsesLanguageCorrection_(True)
handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cgimg, None)
handler.performRequests_error_([req], None)
lines = []
for obs in req.results():
    lines.append((1 - (obs.boundingBox().origin.y + obs.boundingBox().size.height), obs.text()))
lines.sort()          # y_top asc = top-to-bottom reading order
for _, t in lines: print(t)
```
If `obs.text()` is missing on a future version, list `dir(obs)` — the text getter is the one returning the line string (in current pyobjc it is `text()`; `confidence()`, `textObjects()`, `boundingBox()` are the other useful accessors).

- Sort results by `boundingBox().origin.y` DESC (Vision y-axis starts at BOTTOM).
- Sort results by `boundingBox().origin.y` DESC (Vision y-axis starts at BOTTOM).
- Low-confidence lines (<0.5): crop that band (convert y: top = 1−y), upscale 3x LANCZOS, re-OCR.
- Cross-validate org/phone against official websites when a URL is on the card (e.g. 公會官網 confirmed 辰灣地政士事務所).
- `zbarimg -q --raw <img>` for QR codes (brew zbar, installed 2026-08-22).

Never auto-save on first sight of the image.

### Local QR + OCR fallback (no vision model needed)

When `vision_analyze` fails (e.g. provider plan error) or the image is a QR-bearing card, decode locally — this is fully deterministic and faster than a vision call:

```bash
# QR code → URL (exit 4 = no QR found in frame)
zbarimg -q --raw /path/to/card.jpg

# Text OCR: traditional Chinese + English
tesseract /path/to/card.jpg stdout -l chi_tra+eng --psm 3
```

Prereqs (install once): `brew install zbar tesseract` (chi_tra traineddata ships with brew tesseract).

OCR quality tips that proved out on styled shop cards:
- Small CJK brand names often misread. Crop the region, upscale 300–400%, grayscale, normalize, then re-run: `magick in.jpg -crop WxH+X+Y +repage -resize 400% -colorspace Gray -normalize out.jpg` → `tesseract out.jpg stdout -l chi_tra --psm 6`
- Require agreement across ≥2 preprocessing variants before presenting a CJK shop name; if they disagree, ask the user to adjudicate (same rule as the 店名兩次確認 clause above).
- Sweep `--psm 3/6/11` on the full image to find which regions carry text at all; then zoom crops into the promising regions only.

### Non-personal cards: menus / shop flyers

When the image is a **店家菜單／傳單**（無聯絡人、無職稱）而非個人名片，仍可走本流程建立「店家卡」，但欄位對應如下：

- `name`＝店名（如「宸亨海苔飯捲」）；`organization` 填同一店名。
- `phones`＝訂購專線（label「訂購」）；營業時間、低價促銷等放 `resourceIntro` 或 `rawText`，不要硬塞進 address。
- 類別通常「其他」，resourceType 如「餐飲／訂餐」。
- **店名 OCR 兩次確認**：中文店名（尤其首二字）易誤判，務必用 vision_analyze 針對店名逐字二次確認後才給使用者預覽；兩次結果不一致時，請使用者裁決。（vision 不可用時，以本地 tesseract 兩種前處理變體取代，見「Local QR + OCR fallback」。）
- **養護卡／隨附小卡（非典型名片）**：正面是照護說明、Logo 在背面、無職稱電話的卡片也走店家卡流程。`name`／`organization` 用背面 Logo 店名（如「花若手作 Flower Design」），QR 解出的網址存入 `websites`，養護說明全文放 `rawText`。使用者後續補傳另一面時，用 `update_card.py` merge 補欄位，不要另開新卡。
- 其餘流程（同公司偵測、resourceIntro 詢問、確認後寫入）與一般名片相同。

### Multi-image shop cards（正面＋背面兩張照片）

店家卡常分兩張傳來（正面＝聯絡資訊／QR，背面＝店名 logo／標語）：

1. 第一張照正常流程 `save_card.py` 存卡。
2. 第二張（背面）辨識後，把店名、標語併入 `rawText`，用 `update_card.py --id <cardId> --json <patch>` 合併；`card.jpg` 維持用有聯絡資訊的那一面。
3. 背面常只有 logo、沒有 QR（zbarimg exit=4），屬正常，不需另存網址。

### Fallback OCR pipeline（vision_analyze 不可用時）

vision_analyze 回 429／方案限制時，改用本機工具鏈，不要中斷流程：

1. **QR 先解（ground truth）**：`brew install zbar`（一次性），之後 `zbarimg -q --raw <image>`。解出的網址是權威值，直接存 `websites`，不要靠 OCR 重打。exit code 4＝沒有 QR，是有效結果不是錯誤。
2. **文字 OCR**：`tesseract <image> stdout -l chi_tra+eng --psm 3`（tessdata 在 /opt/homebrew/share/tessdata，含 chi_tra）。
3. **字弱時前置處理**（ImageMagick）：先裁切（`-crop WxH+X+Y`），再 `-resize 200~400% -colorspace Gray -normalize -sharpen 0x2`，重跑 tesseract 換 `--psm 6/7/11`。
4. **店名交叉驗證**：中文店名至少 3 次不同裁切／psm，結果一致才給使用者預覽；不一致請使用者裁決（同「店名 OCR 兩次確認」規則）。

## Same-company grouping model

- `organizationKey`: normalized company key (suffixes like 有限公司 stripped)
- `companyGroupId`: shared id for cards of the same company (`co_<hash>` or reused)
- Registry doc: `business_card_companies/{companyGroupId}`

When user later says「把 A 和 B 歸同一家公司」:

```bash
"$PY" "$SCRIPTS/group_company.py" --organization "公司名" --card-ids <id1> <id2> ...
```

List by company:

```bash
"$PY" "$SCRIPTS/list_by_company.py"
"$PY" "$SCRIPTS/list_by_company.py" --organization "公司名"
```

## Vision-unavailable fallback (local OCR)

When `vision_analyze` errors (429 / plan limit), complete the intake locally with `zbarimg` (QR→`websites[]`) + `tesseract chi_tra+eng` (text, crop+upscale via ImageMagick for small fields). Chinese shop names still need ≥2 agreeing OCR passes before preview. Full recipe: `references/ocr-fallback.md`.

## Commands

Compress only:

```bash
"$PY" "$SCRIPTS/compress_image.py" /path/to/card.jpg --out /tmp/card-100k.jpg
```

Seed / refresh categories:

```bash
"$PY" "$SCRIPTS/seed_categories.py"
```

Find same-company matches:

```bash
"$PY" "$SCRIPTS/find_company_matches.py" --organization "範例基金會"
```

Save confirmed card (grouped by default):

```bash
"$PY" "$SCRIPTS/save_card.py" --json /tmp/card.json --image /path/to/original.jpg
"$PY" "$SCRIPTS/save_card.py" --json /tmp/card.json --image /path/to/original.jpg --no-group-with-company
"$PY" "$SCRIPTS/save_card.py" --json /tmp/card.json --image /path/to/original.jpg --company-group-id co_xxx
```

List recent:

```bash
"$PY" "$SCRIPTS/list_cards.py" --limit 5
"$PY" "$SCRIPTS/list_cards.py" --id <cardId>
```

Update fields (merge JSON):

```bash
"$PY" "$SCRIPTS/update_card.py" --id <cardId> --json /tmp/card-patch.json
"$PY" "$SCRIPTS/update_card.py" --id <cardId> --json /tmp/card-patch.json --regroup
```

Delete card (+ image + company registry cleanup). **Confirm with user first.**

```bash
"$PY" "$SCRIPTS/delete_card.py" --id <cardId>
```

## CRUD via Telegram (text)

| Intent | Action |
|--------|--------|
| 查／搜尋 | `list_cards.py` / `list_by_company.py` / `find_company_matches.py` |
| 新增 | OCR flow or manual JSON + `save_card.py` |
| 修改 | Ask which fields → `update_card.py` |
| 刪除 | Confirm name/org → `delete_card.py` |

Never delete without explicit user confirmation naming the person/company.
## Confirmation message template

Send a compact checklist in Chinese. When the UI/channel supports interactive choices, **use a selectable menu instead of asking the user to type confirmation text**:

- 姓名 / 職稱 / 單位
- 電話 / Email
- 建議類別 + resourceType
- 同公司：已有 N 張（列出姓名）／或尚無 → 是否歸同一公司群組？
- 請使用者補充：資源介紹
- Menu choices: `確認加入` / `修改資料` / `取消`
- If OCR is uncertain, make the ambiguous field a selectable correction choice where possible; do not save until the corrected value is confirmed.

## Delivery and link requirement

After a successful save and read-back verification, always include a **clickable business-card detail URL** in the response, together with the saved card ID and company group ID. Resolve the URL from the actual business-card web UI route or returned record; never invent a query parameter or claim a link was verified when only a Firestore ID is available. If the current integration does not expose a verified detail URL, state that plainly and provide the verified app entry URL plus the card ID instead.

## Multiple images for one contact

When the user sends multiple business-card images for the same person, treat them as one contact unless the user says otherwise. Use the image with the primary identity/contact details as the stored `card.jpg`; merge the other image's fields into the same record's `rawText`, tags, and structured fields via `update_card.py`. Do not create a second card merely because the second image has a different layout or supplementary services. Re-read the saved record after the merge.

## Adding categories later

Categories are stored at `business_card_settings/categories`. When the user asks to add a class, update that document (merge) and keep `references/schema.md` in sync. Do not hardcode only in chat memory.

## 使用者確認與完成後回覆偏好

- 需要使用者確認寫入時，優先使用可點選的選單／按鈕，不要求使用者手動輸入固定確認文字。
- 名片成功寫入並完成回讀驗證後，回覆中必須提供可直接點擊的名片超連結；若目前資料模型或 UI 尚未提供可驗證的深連結，先提供已驗證的名片管理頁入口與名片 ID，不得自行猜造 URL。
- 確認前仍須先展示辨識欄位、分類、資源類型、公司群組與不確定欄位；未完成確認不得寫入 Firebase。

## Completion criteria

- User confirmed (including company-group choice when matches exist)
- Firestore doc exists under `business_cards/{id}` with `status: saved`
- If organization present and user accepted grouping: `organizationKey` + `companyGroupId` set
- If image provided: Storage object `business_cards/{id}/card.jpg` and `imageBytes <= 102400`
- User received the saved id (and company group id if any) in Telegram
