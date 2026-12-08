# Named Firestore Databases — Zero-Risk Isolation for Personal Apps

Why: adding collections to `(default)` means editing the shared 1700-line firestore.rules
(with a deny-all tail) — one slip risks every production system. A **named database** gets
its own ruleset, quota, and delete-protection; `(default)` is never touched.

Verified 2026-08-25 creating `personal-habits` (壞習慣存錢桶). Existing named DBs in this
project: `personal-finance-inbox`, `personal-habits`.

## 1. Create a named database (REST API)

```bash
export CLOUDSDK_PYTHON=/opt/homebrew/bin/python3.14
P=repair-website-20251213-v2
TOK=$(gcloud auth print-access-token 2>/dev/null)
curl -s -X POST "https://firestore.googleapis.com/v1/projects/$P/databases?databaseId=<DB_ID>" \
  -H "Authorization: Bearer $TOK" -H "X-Goog-User-Project: $P" \
  -H "Content-Type: application/json" \
  -d '{"locationId":"asia-northeast1","type":"FIRESTORE_NATIVE"}'
```
Response includes the operation; usually `done:true` immediately. List all:
`GET .../projects/$P/databases` and grep `"name"`.

## 2. Client SDK must request the named DB

```js
import { getFirestore } from ".../firebase-firestore.js";
const db = getFirestore(firebaseApp, "<DB_ID>"); // second arg = databaseId
```

## 3. Rules: dedicated file + config carrying the "database" field

Rules file e.g. `ams-source/rules/<db-id>-firestore.rules`. Owner gate copied from the
shop-suite pattern (email == bibo1243@gmail.com + email_verified + sign_in_provider ==
google.com), scoped to `users/{userId}/state/**` with `userId == request.auth.uid`,
deny-all tail at the end.

Config file e.g. `firebase.<db-id>-rules.json`:
```json
{ "firestore": { "database": "<DB_ID>", "rules": "rules/<db-id>-firestore.rules" } }
```
Deploy:
```bash
cd ams-source
firebase deploy --only firestore:rules --config firebase.<db-id>-rules.json --project $P
```
**CRITICAL: omitting `"database"` targets `(default)` — never omit it.**

## 4. Enable delete protection (REST)

```bash
curl -s -X PATCH \
  "https://firestore.googleapis.com/v1/projects/$P/databases/<DB_ID>?updateMask=deleteProtectionState" \
  -H "Authorization: Bearer $TOK" -H "X-Goog-User-Project: $P" \
  -H "Content-Type: application/json" \
  -d '{"deleteProtectionState":"DELETE_PROTECTION_ENABLED"}'
```

## Pitfalls
- gcloud on this Mac: set `CLOUDSDK_PYTHON=/opt/homebrew/bin/python3.14` (system 3.9 deprecated).
- Every Firestore Admin call needs the `X-Goog-User-Project` header or you get a quota-project 403.
