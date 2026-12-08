---
name: deploy-personal-tasks-firebase
description: 安全預覽、部署、驗證或回切 repair-website/public/personal-tasks 的 Firebase Hosting 網站。當使用者要求部署、發布、更新網站、驗證正式站、建立預覽頻道，或還原 tkcy-personal-tasks 時使用；強制鎖定權威來源與獨立 Hosting 設定，建立回復點，依序執行瀏覽器測試，先預覽再正式發布，並回讀正式站雜湊。
---

# Deploy Personal Tasks Firebase

Deploy the personal task manager without publishing unrelated `repair-website` content or replacing newer work with a stale package. Use this skill together with `PersonalApp Critical Change Governance`.

## Fixed deployment identity

Treat these values as invariants unless the user explicitly changes the architecture:

- Authoritative source: `repair-website/public/personal-tasks`
- Derived Hosting package: `repair-website/personal-tasks-deploy`
- Required shared runtime: `repair-website/public/shared/performance-membership.js`
- Firebase project: `repair-website-20251213-v2`
- Hosting site: `tkcy-personal-tasks`
- Firebase config: `repair-website/firebase.personal-tasks.json`
- Production URL: `https://tkcy-personal-tasks.web.app/personal-tasks/`

Never deploy this app with `repair-website/firebase.json`, a workspace-root Firebase config, or a config whose `public` directory is not `personal-tasks-deploy`.

## Hard rules

1. Preserve the dirty worktree. Do not reset, revert, stage, or commit unrelated changes.
2. Flow only from authoritative source to the derived package. Never copy the package back over the source.
3. Do not treat local port `4174`, a URL `_v` value, or a successful build as deployment proof.
4. Do not deploy without a recoverable snapshot and a Firebase preview channel.
5. Do not run fixed-port Chrome browser tests in parallel; they can steal each other's debugging ports and produce false timeouts.
6. Do not bypass expired Firebase credentials with another project, token hack, or generic config. Reauthenticate the expected account.
7. Do not publish if the preview hashes differ, the target site is wrong, or a relevant regression test fails.
8. Do not include Firestore/Storage rules, Functions, Database, or another Hosting site in the same command.

## Workflow

### 1. Lock the authority and blast radius

From the workspace root, inspect before writing:

```bash
pwd -P
git status --short -- repair-website/public/personal-tasks repair-website/personal-tasks-deploy
sed -n '1,180p' repair-website/firebase.personal-tasks.json
```

Confirm the config names site `tkcy-personal-tasks` and public directory `personal-tasks-deploy`. Stop on any mismatch.

Run the bundled read-only check after the package is synchronized:

```bash
python3 /Users/leegary/.codex/skills/deploy-personal-tasks-firebase/scripts/preflight.py --repo .
```

Review every warning about archives, tests, backups, or unexpected public files. Never expose credential files, `.env` files, private keys, exports, or service-account JSON.

### 2. Prove what is currently live

Download at least `index.html`, `app.js`, and `styles.css` from production with a unique cache-busting query and compute SHA-256 hashes. Compare them with the current derived package.

- If live and package match, the package is a valid local representation of the current release.
- If they differ, do not call the package a backup. Preserve the downloaded live files and identify the current Firebase Hosting release before proceeding.

### 3. Create a recovery point

Archive the exact pre-deploy package outside the Hosting public directory:

```bash
cd repair-website
tar -czf "_restore_safety/YYYYMMDD_HHMMSS-before-personal-tasks-deploy.tar.gz" personal-tasks-deploy
shasum -a 256 "_restore_safety/YYYYMMDD_HHMMSS-before-personal-tasks-deploy.tar.gz"
```

Do not put the new snapshot inside `personal-tasks-deploy`.

### 4. Synchronize the derived package deliberately

Preview the delta first:

```bash
cd repair-website
rsync -ain --delete public/personal-tasks/ personal-tasks-deploy/personal-tasks/
```

Review the exact list. If only expected additions/changes appear, synchronize:

```bash
rsync -a public/personal-tasks/ personal-tasks-deploy/personal-tasks/
```

Use `--delete` only when the dry run shows understood stale derived files and a recovery snapshot already exists. Synchronize required `shared/` runtime assets separately and verify their hashes. Run `preflight.py` again; it must report `READY`.

### 5. Check cache and offline versioning

Inspect `index.html`, `app.js`, migration scripts, manifest, and offline tests.

- Keep `currentPreviewVersion`, local asset query versions, and `APP_VERSION` consistent.
- When changing the offline shell, bootstrap, manifest, or Service Worker behavior, bump the shell/migration version consistently and run offline tests.
- Do not bump versions merely to hide a failed deployment; production file readback is the proof.

### 6. Run the validation matrix

At minimum run:

```bash
cd repair-website/public/personal-tasks
node --check app.js
node --test compose-note-ux-contract.test.mjs tag-render-contract.test.mjs task-tree.test.mjs task-view-order.test.mjs keyboard-navigation.test.mjs
node task-title-editor.browser.test.mjs
node mobile-hierarchy-swipe.browser.test.mjs
```

Run browser tests sequentially. If Chrome cannot open its debugging endpoint inside a sandbox, rerun with the required GUI permission; do not rewrite a passing test to avoid the environment restriction.

When native/iOS adapter behavior changed, also run `npm run verify` from `personal-tasks-mobile`.

### 7. Reauthenticate only if needed

Check Firebase CLI access against project `repair-website-20251213-v2`. If credentials are expired, run:

```bash
firebase login --reauth
```

Confirm the intended Google account. Do not change the Firebase project to make authentication errors disappear.

### 8. Deploy and verify a preview channel

Create a unique, short-lived channel:

```bash
cd repair-website
firebase hosting:channel:deploy <release-id> --expires 1d --project repair-website-20251213-v2 --config firebase.personal-tasks.json
```

Require the output to identify site `tkcy-personal-tasks` and package `personal-tasks-deploy`. Then:

1. Download preview `index.html`, `app.js`, and `styles.css` with cache-busting queries.
2. Match their SHA-256 hashes to the authoritative source.
3. Rerun relevant browser tests with `APP_URL` set to the preview URL.
4. Inspect the requested UI on the preview surface when visual behavior changed.

Do not continue if any preview check fails.

### 9. Deploy only the isolated Hosting site

Use the exact command:

```bash
cd repair-website
firebase deploy --project repair-website-20251213-v2 --only hosting --config firebase.personal-tasks.json
```

Read the output. Confirm it found files under `personal-tasks-deploy` and released site `tkcy-personal-tasks`.

### 10. Prove production after release

Do not stop at `Deploy complete`.

1. Fetch production `index.html`, `app.js`, and `styles.css` with a fresh query.
2. Match hashes against the authoritative source.
3. Search production files for the specific changed selectors/functions.
4. Run the relevant browser regressions against the production URL.
5. Report the production link and any cache-refresh instruction only after readback succeeds.

## Stop conditions

Stop and report instead of deploying when any of these occurs:

- Firebase config, project, site, or public directory differs from the fixed identity.
- Source-to-package drift remains after synchronization.
- New or unrelated files appear in the dry-run delta.
- Secret-like files are present in the public package.
- A relevant local, preview, or production test fails.
- Preview or production hashes do not match the source.
- The command would deploy more than the isolated Hosting site.

## Rollback rule

Use Firebase Hosting release history as the first rollback authority. Do not reconstruct an old release from screenshots or overwrite the source with a stale deploy package. Identify the exact previous release, validate it on a preview or equivalent surface, then roll back only the `tkcy-personal-tasks` site.

## Required final report

Report all of the following:

1. Authoritative source used.
2. Exact Firebase project, site, config, and package.
3. Recovery snapshot path and checksum.
4. Local and preview validation results.
5. Production hash/readback and browser-test results.
6. Production URL.
7. Any unresolved warning; never claim success if a stop condition remains.
