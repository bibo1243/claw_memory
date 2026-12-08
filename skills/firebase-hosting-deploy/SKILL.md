---
name: firebase-hosting-deploy
description: "Deploy, verify, and roll back the TKCY AMS Firebase Hosting sites (repair-website-20251213-v2 project). Covers multi-site topology, overlay-deployment detection, API-based rollback, mirror-patch deploys, and the mandatory pre-deploy checks that prevent clobbering codex-overlay releases."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [firebase, hosting, deploy, rollback, tkcy, ams, governance]
    related_skills: [business-card-intake]
---

# Firebase Hosting Deploy (TKCY AMS)

Safe deployment and rollback for the 慈光 AMS portal. **Deploying the wrong tree to the wrong site is the #1 risk** — this project has FOUR live sites fed by different governed sources, and past deploys have silently dropped files.

## Site topology (verify before touching anything)

| Site | URL | Fed by | Notes |
|---|---|---|---|
| `repair-website-20251213-v2` (default) | repair-website-20251213-v2.web.app | OneDrive `個人app/repair-website/ams-source/` (git, V2.1, ~589 files) | Also receives codex-overlay full-mirror deploys |
| `tkcy` | tkcy.web.app | codex-overlay mirrors + occasional cli deploys | The site the user actually screenshots/uses; `/shop-suite/admin`, `/personal-tasks` live here |
| `tkcy-getnote-browser` | tkcy-getnote-browser.web.app | Authority: `repair-website/ams-source/public/getnote-browser/`; deploy package: `repair-website/getnote-browser-deploy/` via `firebase.getnote-browser.json` | Get筆記瀏覽器 dedicated site (created 2026-08-27); pure-frontend, no Firebase auth — creds stay in user localStorage; local smoke: `/tmp/pw-test/gnb-smoke-deploy.mjs` (GNB_BASE env) |
| `tkcy-personal-tasks` | tkcy-personal-tasks.web.app | Authority: `repair-website/public/personal-tasks/`; deploy package: `repair-website/personal-tasks-deploy/` via `firebase.personal-tasks.json` | 個人任務 dedicated site; always snapshot current release, sync authority → deploy package, Preview + hash/browser verify, then live deploy |
| `tkcy-personal-finance` | tkcy-personal-finance.web.app | `repair-website/personal-finance-deploy/` via `../firebase.personal-finance.json` | 安心記 dedicated site (verified 2026-08-25: NOT reachable under tkcy.web.app or default site paths — don't look for it there) |

`~/repair-website/public/` as a generic/default-site deploy tree and `~/repair-website/q-villa-deploy/` are STALE working copies — never deploy them as the default or `tkcy` site. **Exception:** `repair-website/public/personal-tasks/` is the governed authority for the dedicated `tkcy-personal-tasks` site and must be synced only into `personal-tasks-deploy/personal-tasks/`, then deployed with `firebase.personal-tasks.json`. A stale generic tree caused a bad overwrite on 2026-08-22 (recovered via API rollback).

## Mandatory pre-deploy checks

1. **List releases via API** (CLI 15 has no `hosting:releases:list`):
   ```bash
   export CLOUDSDK_PYTHON=$(which python3)
   P=repair-website-20251213-v2; TOK=$(gcloud auth print-access-token)
   curl -s "https://firebasehosting.googleapis.com/v1beta1/sites/<SITE>/releases?pageSize=6" \
     -H "Authorization: Bearer $TOK" -H "X-Goog-User-Project: $P"
   ```
   The `X-Goog-User-Project` header is REQUIRED — without it you get 403 "requires a quota project".
2. **Check labels on the current release.** If `deployment-tool: codex-overlay` (labels like `overlay-version: live-panel-resize11` or `overlay-source: tkcy-personal-tasks`), the live version contains files that exist in NO local tree. A plain `firebase deploy` from ams-source will DELETE those files. Use the mirror-patch path instead (below).
3. **Compare file sets**: manifest JSONs under OneDrive `個人app/repair-website/_restore_safety/*-mirror-live/<site>.json` list every live file+sha256(gzip-9) hash. Walk ams-source/public and diff — if live has files the tree lacks (e.g. 45 `personal-tasks/sw-migrate-*.js`), do NOT deploy the tree directly.

## Deploy paths

### A. Tree deploy (safe only when no overlay active)
```bash
cd "<OneDrive>/個人app/repair-website/ams-source"
# site-specific config (firebase.json there targets the default site; tkcy needs firebase.tkcy-preview.json)
firebase hosting:channel:deploy <ch> --config firebase.tkcy-preview.json --expires 1d
firebase deploy --only hosting --config <cfg>   # or default config for default site
```
ams-source has no `.firebaserc` — create `{"projects":{"default":"repair-website-20251213-v2"}}` first if missing.

### B. Mirror-patch deploy (when overlay files exist only live)
1. Download every ACTIVE file from the manifest (skip `/__/*` reserved paths), `urllib.parse.quote()` paths containing spaces/Chinese chars. Scripted: `scripts/mirror-site.py <site> <out_dir>` (also verifies stability and writes `_mirror_manifest.json`).
2. Verify the mirror is complete before creating a deploy config: expected live file count must equal the mirror file count, and the manifest must exist. A timed-out/partial mirror must never be used as a Hosting public directory.
3. Verify stability: re-download a random sample and byte-compare (manifest gzip hashes may NOT match CDN-served bytes — don't chase that).
4. Snapshot the files you'll edit (`.snapshots/` convention).
5. Apply minimal patches (e.g. add a portal button + permission — see references/deploy-runbook-20260822.md for the 名片資料庫 pattern: PERMISSIONS entry, role permission lists ×11, dashboard button, admin/permissions.html).
6. Add any new directories (e.g. `business-cards/`) from ams-source.
7. Preview channel → verify → site-targeted live deploy → verify.

### C. Small UI-copy changes when local sources are stale
Use this path when the requested visible string exists in the live site but is absent from every plausible local authority tree. Do not fall back to deploying a stale tree: that can remove unrelated live features.

1. Identify the exact live route and asset (`/shop-suite/` vs `/shop-suite/admin`, HTML vs JS/CSS) by fetching the rendered/static files and locating the string.
2. Record the current finalized version and create a standby rollback clone with `versions:clone`; verify the clone is `CREATED`. Also snapshot the exact file and its SHA-256.
3. Mirror the exact finalized version, including all non-reserved files. A sequential mirror may be too slow; a bounded concurrent downloader is acceptable if it verifies every expected file and re-downloads a random stability sample.
4. Patch only the exact label/hint node in the mirror. Exclude deployment config and mirror manifests from the public directory; the deploy file count should equal the live non-reserved file count.
5. Deploy a short-lived Preview channel and verify: target text is absent/present as intended, surrounding form constraints and buttons remain intact, target page returns 200, and the preview file hash equals the patched local file.
6. Deploy the same mirror to the explicitly identified production site. Verify the production route with a cache-busting query, compare the touched-file hash, check the unaffected companion route, and confirm the new finalized release/version.
7. Report the exact target, rollback clone, snapshot path, preview URL, production version, and verification results. This workflow is for narrow UI copy only; behavior/auth changes require the broader test matrix.

**Temporary config path pitfall:** Firebase resolves `hosting.public` relative to the directory containing the `--config` file, not necessarily the shell's current directory. If the deploy config is stored under the mirror directory, set `public` to the mirror-relative path (for example `live-before-deploy`) or store the config at the project root with a project-relative path. Always run a preflight that confirms Firebase can see the configured directory before deploying.

## Named Firestore databases (personal-app isolation)

Personal side-projects get their OWN named Firestore DB instead of touching `(default)` rules — zero risk to production systems. Create via REST API, ship rules with a config whose `firestore.database` field names the DB (**omitting that field silently targets default**), optionally enable delete protection. Full recipe: `references/named-firestore-databases.md`. Live examples: `personal-finance-inbox`, `personal-habits` (both asia-northeast1).

## Default-DB Firestore rules: diagnosis & governed deploy

When a live AMS feature fails with "Missing or insufficient permissions", suspect the hardened `(default)` DB rules before the frontend. Full runbook: `references/firestore-rules-debugging.md`. Essentials:

- Inspect live rules via `firebaserules.googleapis.com` REST: `X-Goog-User-Project` header REQUIRED; default-DB release is named `cloud.firestore`; endpoints are plural `/rulesets` (content in `source.files[].content`; some rulesets are storage-only — check file names before dating a "rules change").
- **Live admin UI ≠ ams-source**: tkcy pages still direct-write collections (`users`) while ams-source moved to callable control planes (`repairAdminQuery`/`repairAdminCommand`). Curl the live page and grep for `updateDoc`/`getDocPath` to see what actually needs allowing.
- Contract tests in `ams-source/tests/*.contract.test.mjs` document intended behavior — read them to tell "rules lockout bug" from "by-design hardening the live UI hasn't caught up with".
- Rules deploys are gated: `firebase.rules-candidate.json` + `config/rules-release-approval.json` (sha256 fingerprints from `node scripts/guard-repair-rules-deploy.mjs --fingerprints`, computed against ams-source ROOT files). The main `firebase.json` has no firestore block — that's normal.
- Admin write paths restored under rules must gate on `hasLegacyPermission(appId, "manage_users")` — never return to any-signed-in-user writes. Preserve invariants: identity fields immutable, role in the 14 legal keys, Q Villa owner UID `HSBgmqbNC1g0jRUWsp6ruyfmHhk1` role untouchable + undeletable.
- 2026-09-06 case (users-collection admin lockout, pending candidate `release-candidates/legacy-user-admin-restore-20260906/`) archived in the reference.

## Firebase Auth email and account lifecycle

For verification-email diagnosis and explicit single-account Auth deletion, follow `references/firebase-auth-email-and-account-lifecycle.md`. This is separate from Hosting deployment: verify the live Auth call path and Identity Toolkit config, interpret `auth/too-many-requests` as Auth anti-abuse throttling, follow clean-URL redirects before hash comparison, resolve exact email → UID before deletion, and verify zero matches after deletion.

## Rollback via API (works when CLI can't)

```bash
# clone previous FINALIZED version
curl -s -X POST "https://firebasehosting.googleapis.com/v1beta1/sites/<SITE>/versions:clone" \
  -H "Authorization: Bearer $TOK" -H "X-Goog-User-Project: $P" -H "Content-Type: application/json" \
  -d '{"sourceVersion":"projects/'$P'/sites/<SITE>/versions/<OLD_VERSION_ID>"}'
# poll the returned operation until done:true → get new version id
# finalize it
curl -s -X PATCH "https://firebasehosting.googleapis.com/v1beta1/sites/<SITE>/versions/<NEW>?updateMask=status" \
  -H "Authorization: Bearer $TOK" -H "X-Goog-User-Project: $P" -H "Content-Type: application/json" \
  -d '{"status":"FINALIZED"}'
```
Keep the cloned-but-unfinalized version as a standby rollback point: clone the good version, leave CREATED, finalize only if needed.

## Verification checklist (after every live deploy)

- `curl -s https://<site>.web.app/` → expected `version:` string present
- New feature markers count (e.g. `grep -c view_business_cards`) matches expectation
- New pages return 200 AND md5 == local file
- Pre-existing overlay files still 200 (`/shared/*.js`, `/personal-tasks/sw-migrate-*.js`)
- `cleanUrls: true` makes `/x/index.html` a 301 to `/x/` — follow redirects (`curl -sL`) before judging 404. When validating HTML content, always compare the followed response body; the non-followed body is only a short `Redirecting to ...` message and can produce a false failed verification.
- For a small UI/microcopy change, validate the rendered-label structure and the unchanged form constraints before deployment; do not add user-facing instructions that contradict client or Firebase Auth rules. See `references/ui-microcopy-rollout.md` for the compact workflow.
- **Extensionless directory URLs don't redirect**: `/personal-habits` is served WITHOUT 301 to `/personal-habits/`, so `<script src="./app.js">` resolves to `/app.js` → 404. In HTML reference assets WITHOUT the `./` prefix (`src="app.js"`, `href="styles.css"`); ES module imports MUST KEEP `./` (`from "./habits-model.js"` — bare specifiers throw "Relative references must start with /, ./ or ../"). Always set `cleanUrls: true` in every site-specific config so preview behaves like live.
- **md5-compare EVERY file you touched** after deploy, not just index.html — a partial `cp` set to the mirror once shipped a stale companion module (pageerror: export not found).
- If Fastly serves stale JS between rapid redeploys, add a `?v=<ts>` cache-buster to your curl check before assuming the deploy failed.

## Pitfalls

- **Multi-file deploy consistency**: when a change spans several files (JS + model + HTML), copy ALL changed files into the deploy mirror before deploying — a stale module in the mirror (e.g. old `habits-model.js` missing a new export) passes local tests but breaks live with "does not provide an export named". After every deploy, grep the LIVE files for each new symbol you added.
- **User style preference — personal-app UI must match 安心記 (personal-finance) design language**: neo-brutalist cream (#FBF0DC bg, #FFFDF8 cards), thick ~2.5px near-black borders, SOLID offset shadows (5px 5px 0), mustard-yellow active tab in pill nav (icon above label), mint-green feature cards, sage-green primary buttons. Do NOT invent new themes (e.g. dark "night-sky" looks) for personal apps — user rejected one on 2026-08-25 and asked for it to be redone to match. Dark styling is acceptable only as an embedded panel (the habit-bank star-sky window).
- **Fastly cache**: `x-cache: HIT` + old `last-modified` ≠ deploy failed; check version via release list or `?cache-bust` before re-deploying in panic.
- **System python3 is 3.9** — no `gzip(mtimes=)`, no match statements. Use `/opt/homebrew/bin/python3.14` for scripts.
- **`firebase hosting:releases:list` does not exist** in firebase-tools 15 — use the REST API.
- **React/JSX syntax check** before deploying big HTML: extract inline `<script>` blocks, `Babel.transform(s, {presets:[['react',{runtime:'classic'}]]})` with `@babel/standalone` (npm i in /tmp; plain `new Function` false-positives on JSX).
- Portal permission gating: buttons check `view_business_cards` in role permissions; `/business-cards/` page additionally hardcodes `ALLOWED_EMAIL = bibo1243@gmail.com` + same permission key — adding the button alone isn't enough for other accounts.
- Listing a release's FILES for mirroring: the releases endpoint carries no file list — use `GET /v1beta1/sites/<site>/versions/<versionId>/files?pageSize=100000` (paths start with `/`; skip `/__/*` reserved paths).
- AI Broker CORS: new frontends calling tkcy-ai-trial-lab must have their Origin added to `個人app/ai-trial-lab/functions/cors-policy.mjs` (whitelist + preview regexes), then `firebase deploy --only functions` from that dir — otherwise every request 403s `origin_not_allowed` even with a valid token. Broker also REQUIRES `Authorization: Bearer <Firebase ID token>` on POST /v1/jobs and GET /v1/workers.
- **Listing live files via REST**: release IDs from `/sites/<site>/releases` are NOT version ids — `/versions/{releaseId}/files` returns `{}`. Instead list `/sites/<site>/versions?pageSize=5` (entries have hex ids + `fileCount`), then fetch `/versions/{hexId}/files?pageSize=100000`. Paths come back leading-slash'd (`/shop-suite/admin.html`) and include reserved `/__/*`.
- **`versions:clone` rollback verification**: operation polling may be unreliable, but current API responses can embed the newly cloned version ID as the final segment of the operation name (verified 2026-08-26 on `tkcy-personal-tasks`). Extract that ID, `GET /v1beta1/sites/<site>/versions/<id>`, require `status: CREATED`, then query `/versions/<id>/files` and verify its file count matches the source. If no usable ID is present, fall back to re-listing versions and finding the new `CREATED` entry.
- **Overlay detection is file-based, not label-based**: a release can show `labels: {}` while overlay-only files are still live. Probe a known overlay-only path (e.g. newest `personal-tasks/sw-migrate-*.js`): 200 online + absent from every local tree ⇒ mirror-patch required.
- **No trailing-slash redirect on Hosting**: `/personal-habits` serves 200 WITHOUT redirecting to `/personal-habits/`, so relative `<link>`/`<script>` assets resolve against the parent dir and 404 (local `python3 -m http.server` DOES redirect — smoke tests pass locally then break live). Share/bookmark the trailing-slash URL, and never "fix" this by stripping `./` from ES-module imports: bare specifiers (`from "habits-model.js"`) hard-fail in the browser with "Failed to resolve module specifier". Module imports MUST keep `./`; plain `href="styles.css"` vs `href="./styles.css"` makes no difference — only the visited URL's trailing slash matters.

- AI Broker CORS: new frontends calling tkcy-ai-trial-lab must have their Origin added to `個人app/ai-trial-lab/functions/cors-policy.mjs` (whitelist + preview regexes), then `firebase deploy --only functions` from that dir — otherwise every request 403s `origin_not_allowed` even with a valid token. Broker also REQUIRES `Authorization: Bearer <Firebase ID token>` on POST /v1/jobs and GET /v1/workers.

## references/ & templates/

- `references/deploy-runbook-20260822.md` — full 名片資料庫 rollout transcript: what was patched where, exact anchors, rollback version ids, verification outputs.
- `references/shop-suite-order-number-rollout.md` — diagnose long order IDs, distinguish stale deployment from intentionally legacy orders, and verify the paired frontend/Functions rollout.
- `references/named-firestore-databases.md` — zero-risk isolation recipe for personal apps (create DB via REST, per-DB rules config with the `firestore.database` field, delete protection).
- `references/tkcy-ecosystem-integration.md` — FIREBASE_CONFIG source, Google-auth/Firestore-rules patterns, personal-tasks AI-Broker API details.
- `templates/ai-proposal-confirm-flow.js` — copy-paste pattern for "AI proposes → user confirms card-by-card or accept-all before apply" (used by personal-habits AI coach; parse/validate/apply + proposal-card UI).
- `references/named-firestore-databases.md` — zero-risk personal-app isolation: create named DB via REST, dedicated rules config (the `firestore.database` field is mandatory), delete protection. Live examples `personal-finance-inbox`, `personal-habits`.
- `scripts/mirror-site.py` — one-command live-site mirror + stability verify for mirror-patch deploys.
- `references/tkcy-ecosystem-integration.md` — client FIREBASE_CONFIG sourcing, Google-auth/Firestore-rules patterns, personal-tasks AI-Broker API (if present).
- `references/named-firestore-databases.md` — isolated per-app Firestore databases (create, per-DB rules deploy, delete protection, client `getFirestore(app, dbId)`); how personal-habits / personal-finance-inbox avoid touching the default DB's deny-all rules.
- `tkcy-ecosystem-integration.md` — client FIREBASE_CONFIG source (masked-key copy workaround), Google sign-in & Firestore rules patterns (shop-suite owner check, deny-all catch-all), personal-tasks AI Broker API (`POST /v1/jobs` kind=chat + polling), online probing quirks (cleanUrls 301s, `/shop-suite/admin` no-slash URL).
