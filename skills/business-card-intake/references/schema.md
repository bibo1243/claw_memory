# Business card schema

Collection: `business_cards/{id}`  
Settings: `business_card_settings/categories`  
Storage: `gs://repair-website-20251213-v2.firebasestorage.app/business_cards/{id}/card.jpg`  
Company registry: `business_card_companies/{companyGroupId}`

## Contact fields

| Field | Type | Notes |
|-------|------|-------|
| `name` | string | required |
| `nameEn` | string | optional |
| `title` | string | optional |
| `organization` | string | optional |
| `organizationKey` | string | normalized company key for matching |
| `companyGroupId` | string | shared id for same-company cards |
| `department` | string | optional |
| `phones` | array | items: string or `{label, value}` |
| `emails` | array | |
| `addresses` | array | |
| `websites` | array | |
| `socials` | array | LINE/FB/etc |
| `rawText` | string | OCR dump |

## Resource / CRM fields

| Field | Type | Notes |
|-------|------|-------|
| `category` | string | from settings list |
| `resourceType` | string | short label of what resource this is |
| `resourceIntro` | string | user-provided introduction |
| `tags` | string[] | optional |
| `metAt` | string | optional |
| `followUp` | string | optional |

## System fields

| Field | Type | Notes |
|-------|------|-------|
| `id` | string | doc id |
| `imageUrl` | string | `gs://...` |
| `imagePath` | string | object path |
| `imageBytes` | number | must be ≤ 100KB |
| `imageBucket` | string | |
| `source` | string | `telegram` |
| `status` | string | `saved` after confirm |
| `ownerUid` | string | optional |
| `createdBy` | string | e.g. `hermes-telegram` |
| `createdAt` | ISO string | |
| `updatedAt` | ISO string | |

## Default categories

1. 贊助商／企業
2. 政府／公部門
3. 社福／NPO 同業
4. 醫療／專業人士
5. 志工／個人
6. 媒體／公關
7. 其他

## Same-company grouping

- `organizationKey` is derived from `organization` (NFKC, lower, strip punctuation/spaces, strip suffixes like 有限公司／基金會).
- Cards that share the same key get the same `companyGroupId` when the user accepts grouping.
- `business_card_companies/{companyGroupId}` stores `displayName`, `organizationKey`, `cardIds`, `cardCount`.

## Example confirmed JSON

```json
{
  "name": "王小明",
  "nameEn": "Ming Wang",
  "title": "執行長",
  "organization": "範例基金會",
  "organizationKey": "範例",
  "companyGroupId": "co_example",
  "department": "",
  "phones": [{"label": "手機", "value": "0912-345-678"}],
  "emails": ["ming@example.org"],
  "addresses": ["台中市"],
  "websites": ["https://example.org"],
  "socials": [],
  "rawText": "...",
  "category": "社福／NPO 同業",
  "resourceType": "專業諮詢",
  "resourceIntro": "長期協助非營利組織治理與募款顧問",
  "tags": ["治理"],
  "metAt": "交流會",
  "followUp": "",
  "source": "telegram"
}
```
