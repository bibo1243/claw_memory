# Deploy runbook: 名片資料庫 portal button (2026-08-22)

Session transcript condensed. Goal: add「名片資料庫 🪪」to the AMS portal menu on tkcy.web.app (and default site).

## Key version IDs (Firebase Hosting REST)

| Site | Version | Meaning |
|---|---|---|
| default | `66f7975dc3721586` | 8/17 codex-overlay `tkcy-personal-tasks` — GOOD version (has biz cards button + business-cards/ page already!) |
| default | `f24c0ea544052f5d` | 8/22 accidental cli-firebase overwrite from stale ~/repair-website/public (199 files) — rolled back same day |
| default | `7d08ce62fa23c94c` | rollback clone of 66f7975dc3721586, FINALIZED — current good live |
| tkcy | `903e4edc4f1976d8` | 8/17 codex-overlay, current live (V2.0 + overlay, NO biz cards) |
| tkcy | `49cd54c2afa8f7bc` | cloned standby rollback point (CREATED, not finalized) |

## Patch anchors (portal index.html, tkcy V2.0 live)

1. PERMISSIONS dict — after `view_senior_team: { label: '顯示「資厚團隊」按鈕' ... }` line:
   `view_business_cards: { label: '顯示「名片資料庫」按鈕', category: 'portal', desc: '控制入口網站是否顯示名片／NPO 資源資料庫按鈕' },`
2. Role permission arrays — 11 occurrences of
   `'view_hr_performance_appraisal', 'view_hr_system_issues', 'view_hr_attendance_summary', 'view_health_guard', 'view_volunteer_midterm', 'view_senior_team'`
   append `, 'view_business_cards'`
3. Dashboard section 社資與資深團隊 — after senior-reading button:
   `(role !== Role.PENDING && hasPermission(rolePermissions, role, 'view_business_cards')) && { key: 'business-cards', label: '名片資料庫', icon: '🪪', href: '/business-cards/', tone: 'violet' }`
4. admin/permissions.html — same permission-dict entry + 11 role lists (12 markers total)

Expected marker counts after patch: index.html `view_business_cards` = 13, permissions.html = 12.

## ams-source V2.1 differences (why not direct deploy)

ams-source already has the feature (2 markers: permission dict uses desc suffix「目前僅限指定帳號可用」, button uses `hasLegacyPortalPermission('view_business_cards')` instead of `hasPermission(...)`). BUT ams-source lacks 51 live overlay files (45× `personal-tasks/sw-migrate-*.js`, CONTEXT.md, ADR docs, `/q-villa-street/assets/*`, `/shop-suite/admin-Lee的MacBook Pro.html`) → direct deploy would drop them. Hence mirror-patch on the live 406-file set.

## business-cards page gate (both sites identical, from q-villa-deploy/business-cards/)

```
ALLOWED_EMAIL = "bibo1243@gmail.com"; PERMISSION_KEY = "view_business_cards";
```
email mismatch → gate message 僅開放 bibo1243 使用. md5 of page = f98e7034303867816f1618ad26b1e1cb (as of 2026-08-22).

## State after 2026-08-23 rollout (COMPLETE)

- Both sites live with 名片資料庫 button: default = `7d08ce62fa23c94c` (rollback clone), tkcy = `ef1135e81670388b` (cli-firebase, mirror-patch deploy of /tmp/tkcy_mirror, 405 files = 404 live mirror + business-cards/index.html).
- Deployed via /tmp/tkcy_deploy staging dir (firebase.json = copy of ams-source/firebase.tkcy-preview.json + .firebaserc with project default). Preview channel `tkcy--bizcards-rollout-5gfgmvto` verified before live (markers 13/12, business-cards 200+md5 match, overlay files 200).
- Live tkcy verification passed 2026-08-23: index markers 13, permissions page 12, business-cards 200 md5 f98e7034303867816f1618ad26b1e1cb, overlay files (/shared/*.js, sw-migrate, q-villa assets, personal-tasks/) all 200.
- Standby rollback clone `49cd54c2afa8f7bc` is now STALE (pre-feature 8/17); future rollback = clone `ef1135e81670388b` instead.
- REMAINING housekeeping (optional): sync the two patched files (index.html, admin/permissions.html) back into OneDrive ams-source git so future tree deploys carry the feature; /tmp/tkcy_mirror and /tmp/tkcy_deploy are disposable.

## Rollback if tkcy live deploy goes wrong

Finalize standby: PATCH sites/tkcy/versions/49cd54c2afa8f7bc?updateMask=status → {"status":"FINALIZED"} (creds: gcloud bibo1243, header X-Goog-User-Project: repair-website-20251213-v2).
