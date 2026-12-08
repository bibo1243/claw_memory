---
name: personal-page-app-builder
description: "Build standalone page apps (小工具/個人app) inside the TKCY 個人app repair-website repo: repo layout & file conventions, shared Firebase auth/config, AI Broker chat integration, Web Audio button SFX, Playwright + vision review QA loop, and the grill-first governance rule."
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [tkcy, personal-app, frontend, firebase, playwright, qa]
    related_skills: [firebase-hosting-deploy]
---

# Personal Page App Builder (repair-website)

How to build a new standalone page app (e.g. 安心記 personal-finance, 壞習慣存錢桶
personal-habits, shop-suite) inside OneDrive
`個人app/repair-website/ams-source/public/<app-name>/`. For deployment see the
`firebase-hosting-deploy` skill (mirror-patch for tkcy.web.app; dedicated sites use
their own `../firebase.<app>.json`). To install a finished app on a phone (PWA
加入桌面, incl. Huawei HarmonyOS/EMUI branches), see
`references/mobile-install-pwa.md`. Repo location fact (2026-10-02 verified):
`ams-source/` exists only under OneDrive `個人app/repair-website/` — NOT under
`~/repair-website/`. To recover session context for these apps, grep codex
transcripts at `~/.codex/sessions/YYYY/MM/DD/*.jsonl` (filter by the
`"cwd":"…/個人app"` field); Hermes session_search does not index codex sessions.

## Governance first (mandatory)

`.cursor/rules/personalapp-agents.mdc` requires: any UI/interaction change runs the
**grill-me** interview (`個人app/.agents/skills/grilling/SKILL.md`) before code —
one decision question at a time via clarify(), recommended answer attached, facts
self-researched (never ask what the repo can answer). Do not implement until the
user confirms shared understanding. High-risk ops (Firebase hosting/DB, deploys,
回切) additionally require rollback points + preview verification.

## Isolated UI continuation and delivery acceptance

When Gary asks to continue an isolated test UI and explicitly requires browser tests GREEN plus a delivery package, **core/model tests alone are not completion**. Reuse the existing acceptance contract and approved scope rather than restarting design discovery. Finish the actual controls, exercise real browser interactions/downloads, and validate the artifact the recipient will open.

- Keep production originals untouched; use synthetic fixtures and separate storage keys. Never copy production credentials into an isolated demo. Label demo role/maintenance controls as demonstrations, not authentication or authorization.
- Run the existing browser test to establish RED, then implement to GREEN without weakening its assertions. Verify served page identity, not merely HTTP 200: a directory listing can also return 200. Bind the local server explicitly to loopback and set an explicit document root; inspect ownership before stopping any process.
- File-picker recovery flows must allow selecting the **same backup again** after a stale-preview conflict. Capture the File object, clear the input value, then validate the captured object; invalidate the old plan immediately and guard asynchronous preview completion against a newer selection.
- For a promised single-file/offline artifact, inline required assets and execute the acceptance flow via `file://`; HTTP success does not prove direct-open success. Reuse the behavioral contract through an explicit base-URL parameter or a narrow adapter, keeping the assertions intact.
- Build the ZIP with a strict file allowlist. Extract it into a fresh temporary directory, assert contents match the intended artifacts byte-for-byte, and launch the extracted HTML in a real browser. Verify downloads, console/page errors, external requests, and responsive overflow. A desktop narrow viewport is not evidence of actual phone/browser support.
- Recheck that the bundle contains the **current** source after final tests, especially if another worker may edit the project. Keep test logs, screenshots, download evidence, SHA-256 manifests, and an acceptance summary outside the recipient package unless deliberately included.
- State scope honestly: JSON dataset backups may exclude image bytes; checksums are not signatures; localStorage snapshot checks plus a single write are not database transactions or cross-tab linearizability. Never call simulated roles real access control.

### Scope-preserving filter UI changes

For “修改篩選 UI，其他功能不變”, preserve the existing visual language and business logic; do not interpret filter visibility controls as table/CSV column selectors. If the requested interaction is unspecified, retrieve the approved brief or ask one targeted question rather than inventing requirements.

- When optional filter controls are requested, show a checkbox for each supported filter. Explicitly define whether hiding clears or disables its condition; prevent invisible active filters. Preserve existing default visibility unless the approved brief says otherwise, and reset pagination when conditions change.
- When editable suggestions are requested, keep free text plus a real selectable control. Derive deduplicated nonempty choices from the complete current dataset, not the filtered subset; rebuild after restore/data replacement so stale values disappear. Keep semantic states (e.g. zero/in-stock/low) as fixed choices rather than treating them as raw dataset values. Render dataset text with textContent, not HTML interpolation.
- Test visibility and clearing, typed and selected values, deduplication, independence from other filters, and replacement after restore. Assert the table and downloaded CSV headers are unchanged, and that filtered CSV contains all matches rather than only the visible page.
- Diagnose native-select tests by inspecting options, selectedIndex, and resulting input/filter state before retrying key sequences. Playwright select_option/selectOption exercises the real native select and change handlers; assert the downstream result. Do not claim this proves OS popup keyboard accessibility—test that separately when required.
- Before replacing a delivery, preserve the prior artifact and hashes. Give the new ZIP/HTML explicit matching version names; make the README refer to the exact packaged filename. Test the versioned ZIP extracted into a fresh directory, not merely a generic alias. Hash unchanged core/limit files against the backup when claiming “other functions unchanged”, and rerun the original browser/offline regression contract.

Worked acceptance details and reproducible patterns: `references/isolated-offline-ui-delivery.md`. Filter-specific acceptance matrix and versioned artifact recipe: `references/filter-ui-offline-regression.md`.

## File conventions (follow 安心記/personal-habits shape)

```
<app>/
  index.html          # zh-Hant, viewport-fit=cover, theme-color, tabs+pages shell
  styles.css          # CSS custom props palette, rounded cards, keyframe animations
  app.js              # ES module; Firebase init + render + event delegation
  <app>-model.js      # PURE functions: normalize/clamp/mutations returning {state, events}; no DOM/Firebase
  <app>-model.test.mjs# node --test unit tests over the model
```

- **Model layer discipline**: all business logic as pure functions that take
  `(prevState)` deep-cloned via `JSON.parse(JSON.stringify())`, return
  `{ state, events }` where events are string tokens the UI maps to sfx/animations.
  Throw Error with 中文 message for invalid moves; app.js catches → toast + error sfx.
  Unit-test the model headlessly (`node --test`) before any browser work.
- **Pitfall**: clamp helpers must guard `Number.isFinite(min/max)` before
  `Math.min(undefined, n)` → NaN silently corrupts timestamps (bit personal-habits).
- Persist through one `persist()` chokepoint: cloud `setDoc` when signed in,
  localStorage otherwise; demo mode = separate data, never writes cloud.
- All data normalized on load: drop records referencing unknown ids, clamp ranges,
  keep schema version field.

## Shared Firebase facts

- Project `repair-website-20251213-v2`; web config already lives inline in
  `ams-source/public/shop-suite/app.js` (`FIREBASE_CONFIG` const ~line 160) — copy
  from there rather than asking the user. Note: Hermes file-read may redact the
  apiKey value; copy it programmatically (sed/python) without printing it.
- Auth pattern: Google popup, allow-list `bibo1243@gmail.com`
  (shop-suite `isShopSuiteOwner()` strict form: email_verified + provider google.com).
- Firestore: default DB has deny-all tail rule — for a new app prefer an isolated
  **named database** (see firebase-hosting-deploy → references/named-firestore-databases.md),
  per-DB rules file deployed with its own `firebase.<app>-rules.json`.
- AI chat: personal-tasks AI Broker at `https://tkcy-ai-trial-lab.web.app`,
  `POST /v1/jobs {kind:"chat", prompt, context:{systemPrompt,...}}` then poll
  `GET /v1/jobs/{id}` until `completed`, read `.output`. Access gate mirrors
  personal-tasks `ai-access.mjs` (AI_ALLOWED_EMAIL bibo1243@gmail.com or user's own API key).
- External data-source apps (e.g. getnote-browser reading Get筆記 OpenAPI): see
  `references/getnote-openapi.md` for endpoints/auth/CORS/limiting + the
  one-shot-credential-hash-URL pattern. Key design rule: never bake user API keys
  into repo code — ship a key-entry UI plus a `#k=…&c=…` hash URL that stores to
  localStorage then erases itself via history.replaceState; verify the key with
  curl BEFORE building against it (Gary once pasted doc placeholder values).

## UX standards Gary expects (from grilled decisions)

- 預設風格：安心記同款 neo-brutalist（cream #FBF0DC、粗黑框 2.5px、實心偏移陰影、mustard 強調）。
- **資訊面板預設常駐可見**（2026-08-26 月曆：Gary 明確選「固定常駐」而非點按展開或彈窗）——不要把 Gary 可能隨時要看的導覽/篩選 UI 收進摺疊。
- **任何等待/限流狀態要有回饋**：倒數計時＋完成後的「立即重試」按鈕，不要只丟一個錯誤訊息就停（getnote-browser 429 倒數條模式）。
- **中文語系**：UI 一律繁體；查詢詞送給簡體資料源前自動 OpenCC 轉簡體，並在結果提示轉換內容。

- 錢包/wallet visual style: night-sky gradient bg + gold stars + warm orange wallet
  card; rounded panels, glassy blur; every action shows cost/gain (+10 能量 etc).
- **Every button plays a short playful synthesized sound** (Web Audio oscillators —
  pop/coin/star/seal/error kits, no audio files). Sound toggle persisted.
- Max animation: number bump, slot plop, confetti, star fly-to-sky, page transitions;
  respect prefers-reduced-motion. Mobile-first (~420px), safe-area insets.
- Emoji as icon system; SVG hand-drawn shapes for collectible art (12 shapes × 9 colors = 108 styles pattern).

## QA loop (proven)

0. API reference: `references/getnote-openapi.md` — Get筆記/得到大腦 OpenAPI endpoints,
   auth headers, rate-limit numbers, field gotchas (verified live 2026-08-26).
1. `node --check` every JS file; `node --test *-model.test.mjs` green.
2. Serve: `cd ams-source/public && python3 -m http.server 8923` (background).
   ## Apps backed by external REST APIs (no Firebase auth)

   Some apps just call an external vendor API directly from the browser (e.g.
   Get筆記/得到大腦 openapi.biji.com — CORS fully open). Pattern: no Firebase init,
   credentials entered in-app and stored in localStorage (`<app>.creds.v1`),
   support a one-shot setup URL hash `#k=<key>&c=<id>` that saves creds then
   scrubs itself via `history.replaceState`. For rate-limited vendors: serialize
   requests through one queue helper (`whenIdle()`), auto-retry 429 once after
   ~1.1s, mark the failing credential cooling (~65s) and rotate to the next saved
   key before falling back to a visible countdown bar with a manual retry button.
   繁體 UX: load OpenCC-js from CDN (`opencc-js@1.0.5/dist/umd/full.min.js`) and
   convert queries 繁→簡 before hitting CN vendors; highlight matches against BOTH
   variants by wrapping hits in `<mark>` via DOM TreeWalker (never innerHTML).
   Details: `references/getnote-openapi.md`.

   ## QA loop (proven)

   1. `node --check` every JS file; `node --test *-model.test.mjs` green.
   2. Serve: `cd ams-source/public && python3 -m http.server 8923` (background).
      The server dies often (port conflicts with leftover processes, OneDrive stalls);
      before blaming the app, `lsof -ti :PORT | xargs kill -9; sleep 1` then relaunch and
      curl-check 200 first. A hung server gives TCP-connect-but-empty-reply.
   3. Playwright smoke (install once: `mkdir -p /tmp/pw-test && cd /tmp/pw-test &&`
      `npm i playwright && npx playwright install chromium`). Script asserts: title,
      tab switching, demo-mode flows, quota consume→seal→permit-open, check-in energy math,
      star picker opens with N options, zero pageerrors. Keep the per-app smoke script in
      /tmp/pw-test/ (e.g. gnb-smoke.mjs) and EXTEND it every time a new feature lands —
      it doubles as the regression suite for later changes. Update its selectors/flows when
      the UI changes or it fails misleadingly (e.g. auto-opened settings panels make a
      second toggle click CLOSE the panel — assert visibility before clicking).
      re-shoot until clean (took 2 rounds for tab clipping + moon overlap).
   5. Then hand off to firebase-hosting-deploy for mirror-patch/preview/live.

   Get筆記瀏覽器 (getnote-browser) 的 OpenAPI 端點、限流輪替、萬年曆泡泡與橡皮筋實作陷阱：
   see `references/getnote-browser-app.md`。

### Playwright smoke patterns that caught real bugs (getnote-browser, 2026-08-26)

- **Render-after-finally bug**: calling `renderList()` inside `try` while `finally`
  still flips `state.loading=false` afterwards → UI stuck on spinner forever even
  though data arrived. Fix: do final render AFTER the try/catch/finally completes
  (pass failure out via a `let failedMsg` declared OUTSIDE the `try` — declaring it
  inside puts it in TDZ for the catch block, which throws `ReferenceError` only at
  runtime). `node --check` does NOT catch either class of bug; only the browser
  smoke does.
- **Object identity matters**: merging fetched detail into list data with
  `arr[i] = {...arr[i], ...patch}` breaks card closures holding the old object
  reference (downloaded MD silently lacked the transcript). Use in-place
  `Object.assign(arr[i], patch)` when DOM closures capture item references.
- **Relative "today" chip**: a `+0 days` jump button is a no-op on any other date.
  "今天" must jump absolutely to `localToday()`.
- **Overlay click-through**: clicking an element under a modal overlay times out
  weirdly in Playwright (element "not visible"); close the modal first. Wait for
  hidden overlays with `{ state: 'attached' }` on `.hidden`, not default visible-state.
- **Mock-route shape**: intercept `**/api-host/**` before navigation, return
  cursor-paginated pages, assert call count + rendered card count + downloaded file
  content (`page.waitForEvent('download')` + `download.saveAs`). For live E2E with a
  real API key, inject creds via URL hash (`#k=..&c=..`) that the app stores into
  localStorage then strips via `history.replaceState` — key never persists in URL,
  code, or repo.
- Real-data screenshot review: wait ~400ms after modal open or vision review sees
  the slide-up animation mid-flight and reports phantom transparency/overlap.

## External API integrations in personal apps

Get筆記（得到大腦）OpenAPI verified end-to-end: pure-frontend static page works
because CORS is open. Full endpoint/auth/field notes →
`references/getnote-openapi.md`. General pattern: verify user-supplied keys with one
cheap curl BEFORE building; design the app to take keys at runtime (settings panel +
one-shot URL-hash bootstrap) instead of hardcoding placeholder keys from the chat.

## External data APIs

- **Get筆記（得到大腦）OpenAPI** — pure-frontend calls work (server sends CORS `*`): endpoints, auth headers, response shapes, note-type semantics, key provisioning (web 知識庫「API 設置」keys vs CLI-issued `gk_live_…`+`cli_…` pairs), quota, and the `#k=<key>&c=<clientId>` URL-hash credential-bootstrap pattern → `references/getnote-openapi.md`. Live example app: `ams-source/public/getnote-browser/`.

## Pitfalls

- **Patch tool on large files**: oversized patches stall the stream mid-call and
  can leave half-applied edits. Break big changes into several small patches, and
  re-read (offset/limit) after any failure — a failed patch may still have applied
  part of its content.
- **UI/interaction decisions → grill first** (governance rule above), BUT Gary
  answers fast and expects momentum: present ONE question with a recommended
  default via clarify(), then build immediately. Don't re-ask what code/screens
  already answer. He picked 固定常駐 over an expandable panel for the getnote
  calendar; he asks for 橡皮筋 range-select + per-cell tint blocks as standard
  calendar affordances.
- tkcy.web.app paths 404-check trap: `cleanUrls:true` makes `/x/index.html` a 301;
  follow redirects before judging. Some assets referenced by live pages aren't
  fetchable by guessing URLs — read source copies in the repo instead.
- When appending large JS via terminal heredoc, emoji trigger security-scan flags
  (variation selectors) — harmless, auto-approved, but prefer write_file/patch for files.
- Remove unused imports after refactors AND grep for names you dropped (a "cleanup"
  broke STAR_SHAPES at runtime even though node --check passed — module imports fail
  only when executed in browser; always re-run the Playwright smoke after import edits).
- Async render-order: never call renderX() inside the try block while a `loading`
  flag still guards it — the finally that clears the flag runs AFTER your render,
  so the UI shows the spinner forever. Pattern: let failedMsg=null; try{...}catch{
  failedMsg=msg}finally{loading=false}; then render ONCE after (renderError or render).
- Spreading a new object (`notes[i] = {...old, ...fetched}`) silently breaks event-handler
  closures bound to the OLD object reference — downloaded/exported data goes stale.
  Use `Object.assign(notes[i], fetched)` for in-place merges feeding live cards.
- Absolutely-positioned badges (batch checkboxes, stickers) require the card to have
  `position: relative`, else every badge flies to the page's top-left corner and looks
  like a mystery clipped button. One-line fix, very confusing screenshot.
- Multi-char label lookup by string indexing (`'週日週一週二'[d]`) yields ONE character;
  use an array `['週日','週一',…]`.
- Playwright: synthetic `el.click()` does NOT fire `pointerdown`/`pointerup` listeners —
  dispatch real `new PointerEvent(type, {bubbles:true, clientX, clientY})`. And
  `waitForSelector('#x.hidden')` waits for VISIBILITY (never true); use
  `{ state: 'attached' }`.
- Remote APIs with per-second QPS caps: on 429 rotate to the next credential if the app
  holds several, otherwise queue (await-until-idle helper) instead of dropping the user's
  action silently; auto-retry once after ~1.1s. A dropped follow-up request after a long
  scan looks like "results vanished" to the user.

## Session-proven examples

- Get筆記瀏覽器 (public/getnote-browser/) — calendar bubbles, rubber-band range select,
  batch merge-export, multi-key rotation, semantic+exact search with <mark> highlighting.
  Its upstream API knowledge bank lives in references/getnote-openapi.md — read it before
  touching any 得到大腦/biji.com integration.
- Render functions must run AFTER `state.loading = false`, not inside the try block:
  calling `renderList()` before the finally resets the flag renders the spinner state
  forever even though data arrived (bit getnote-browser; symptom: cards=0, stats correct).
- To update list objects that rendered card closures already captured, mutate in place
  with `Object.assign(state.notes[i], fresh)` — replacing via `state.notes[i] = {...}`
  leaves download/click buttons holding the STALE pre-fetch object (missing transcript).
- Absolutely-positioned badges inside cards (`position:absolute; left/top:-11px`) need
  the card itself to have `position: relative`, else every badge piles up at page origin
  and looks like one stray clipped button. Caught only by screenshot review — always
  screenshot the batch/checkmark-style UI states, not just the default view.
- When patching code inside a while-loop, re-read the region afterwards: fuzzy patch
  matching has twice corrupted loop bodies (duplicated an increment line, swallowed
  `pages += 1`) while still reporting lint ok. `node --check` catches syntax, not logic.
- Very large single patch calls can stall the model stream mid-write; split big edits
  into several small anchored patches (<8K tokens each).
- Local `python3 -m http.server` on OneDrive-backed dirs dies or hangs silently between
  calls. Symptom: curl gets 000/empty reply while `lsof -i :PORT` shows an IPv6 LISTENer
  that accepts TCP but never responds. Fix: `lsof -ti :PORT | xargs kill -9`, relaunch as
  background process, verify with curl BEFORE running any Playwright suite.
- Get筆記（得到大腦）OpenAPI integration (endpoints, auth, QPS rate-limit handling,
  semantic-recall vs exact-match filtering, 繁簡 highlighting): see
  `references/getnote-openapi.md`. Live app: `ams-source/public/getnote-browser/`.
- **Render-after-finally bug**: calling `renderList()` inside a `finally { loading=false }`
  block reads stale state if the call was made BEFORE `loading` was reset (e.g. an early
  `renderList()` at function start shows the spinner forever). Set a `failedMsg` var in
  catch, reset flags in finally, THEN render once at the end of the function.
- **Playwright synthetic events don't fire pointer listeners**: `.click()` only dispatches
  `click`; components listening on pointerdown/pointerup (drag-select, rubber-band) never
  see it. In tests, dispatch real PointerEvent sequences (`pointerdown` → `pointermove` →
  `pointerup`) via `page.evaluate`, and wait on app-state text (e.g. stats line) rather
  than element visibility.
- **Async page state races the test**: month-long scans take seconds (12 pages × QPS
  limits). Never assert counts after a fixed sleep — poll with `waitForFunction` on a
  completion signal (spinner gone + count ≥ N), or you'll flag good data as missing.
- **CSS absolute children need the parent positioned**: a badge/checkmark with
  `position:absolute; left:-11px; top:-11px` inside an unpositioned card flies to the
  viewport corner — vision review will show it as a mystery cropped button at screen
  edge. Add `position:relative` to the card class.
- **Object.assign, not spread, when closures hold references**: merging fetched detail
  into list items must mutate in place (`Object.assign(state.notes[i], detail)`); replacing
  with `{...old, ...new}` leaves card click/download closures pointing at the stale object.
- Vendor APIs may return HTTP 200 with `success:false` in JSON — treat that as failure;
  also probe BOTH credential orderings before declaring keys invalid (some vendors use
  key-vs-client-id pairs where either header swap silently 401s).
- Async render race: calling `renderList()` inside a try block while `state.loading`
  is still true renders the spinner forever (the finally that clears the flag runs
  AFTER your render). Pattern that works: capture `failedMsg` in catch, clear
  `state.loading` in finally, THEN render once after the try/catch/finally.
- Stale closures over list data: card buttons close over the note object. When a
  detail fetch enriches a note, merge IN PLACE (`Object.assign(notes[i], d.note)`) —
  spread-replacing `notes[i] = {...}` leaves every existing button reading the old
  object (downloaded MD silently missing audio.original).
- Absolutely-positioned badges/checks on cards need the parent `.note-card { position:
  relative }` or they all stack at page origin — vision review flagged floating circles
  as a "mystery yellow button". One line, easy to forget.
- Rubber-band / drag selection: listen for pointerdown/pointermove/pointerup on the
  grid container + `elementFromPoint()` for hover cell; set `touch-action: none` so
  mobile drags don't scroll. In Playwright, synthetic `.click()` does NOT fire these —
  dispatch real `PointerEvent`s (down→move→up) in `page.evaluate`.
- Interacting async loads: when an action can fire mid-scan, queue behind
  `whenIdle()` instead of early-returning, or user gestures get silently dropped.
- Health-check the dev server (`curl -o /dev/null -w "%{http_code}"`) immediately
  before running the Playwright suite — long sessions accumulate dead/zombie
  python http.servers on the same port and the suite fails confusingly at goto.
- For rate-limited third-party APIs (e.g. 2 QPS), the proven UX: store MULTIPLE keys,
  auto-rotate on 429, fall back to sleep+retry, show a live countdown bar with a
  manual "立即重試" button. See references/getnote-openapi.md for the Get筆記 case study.
- **Render-after-loading-bug**: calling renderList() inside `try` before `finally` resets
  the loading flag → UI stuck on spinner forever. Pattern: catch stores `failedMsg`,
  finally clears flags, render exactly once afterwards.
- **Closures hold stale data**: when a detail fetch enriches list items, merge with
  `Object.assign(state.notes[i], detail)` (in-place) — replacing via `{...old,...new}`
  leaves per-card click handlers pointing at the old object (symptom: downloaded MD
  missing transcript).
- **Testing pointer-drag UI**: synthetic `.click()` does NOT fire pointerdown/pointerup
  listeners. In Playwright use page.evaluate with `new PointerEvent(type,{clientX,
  clientY,bubbles:true})` and real getBoundingClientRect coords; locate cells by
  dataset attributes, never by text content (badges/numbers live in the same node).
- **Zombie http.server on macOS**: port shows LISTEN but curl returns 000/empty reply →
  `lsof -ti :PORT | xargs kill -9` then relaunch; a background proc showing "exited"
  doesn't mean the port is free.
- **Local http.server flakiness on this Mac**: servers die silently between turns
  and sometimes hold a zombie port that accepts TCP but never replies. Before
  blaming the app, `curl -o /dev/null -w "%{http_code}"` the URL; if 000, check
  `lsof -i :<port>`, kill -9 the stale PID, restart via terminal(background=true).
  Also: `python3 -m http.server` binds IPv6 here — curl localhost may 000 while
  127.0.0.1 connects; test both before killing anything.
- **Playwright + pointer-event UIs**: synthetic `.click()` does NOT fire pointer
  events — rubber-band/pointerdown-based controls need dispatched PointerEvents
  (`new PointerEvent('pointerdown', {bubbles:true, clientX…})`) or real mouse.
  Grids with child badges: locate cells by `data-key`, never by textContent
  (badge digits pollute it). Wait out slide-in animations (~400ms) before design-
  review screenshots or vision sees half-transparent overlays and invents bugs.
- **Rate-limited APIs behind multi-pass scans**: when one user action triggers a
  second fetch wave right after a first (e.g. month-stats scan then range load),
  QPS limits silently drop wave two → list renders empty with no error. Fix =
  queue (wait for in-flight scan) + retry-once-on-429/5xx after ~1.1s inside the
  apiGet wrapper, not per-caller sleeps.
- **Vision design reviews hallucinate**: OCR misread copy ("還總成功！" for
  「連線成功！」), misjudged mid-animation screenshots as transparency bugs, and
  flagged "今天 missing" when today was simply the selected day. Verify claimed
  text bugs against source before editing, and confirm data-consistency complaints
  programmatically (bubble sum vs list count) before "fixing".
- **Async render-order bug** (cost 2 debug rounds): calling `renderList()` inside the
  `try` block of an async loader runs while `state.loading` is still true, so it renders
  the spinner forever. Set `failedMsg = err.message` in catch, flip `state.loading=false`
  in `finally`, THEN render after the try/catch completes.
- **Spread-merge breaks closures**: replacing a state array item with
  `arr[i] = {...old, ...fresh}` leaves card event handlers pointing at the stale object
  (downloaded file silently missing new fields). Use in-place `Object.assign(arr[i], fresh)`
  so existing references see the update.
- **Playwright waits on hidden-by-design elements**: `waitForSelector('#x.hidden')`
  defaults to visible-state and times out forever — pass `{ state: 'attached' }`.
  Also: clicking elements under a modal overlay clicks the overlay instead (close the
  modal first or scope selectors), and `locator.filter({ hasText })` matches the whole
  subtree including count bubbles — compare `childNodes[0].textContent` for exact cell text.
- **Zombie dev servers on OneDrive paths**: `lsof -ti :PORT | xargs kill -9` before
  rebinding; a killed Hermes background session can leave python http.server alive but
  non-responsive (`curl` returns 000 / empty reply). Verify with curl, not process list.
- **Calendar/count UI over paginated APIs**: scan newest→oldest accumulating per-day
  counts, render after EVERY page (progressive fill) — one page of 50 can cover days,
  and a "wait for full scan" test will false-fail; tests should poll for ≥1 bubble then
  quiescence. Cache scanned months in a Set to avoid refetching on month navigation.
  Absolute-jump buttons ("今天") not relative (+0): relative no-op when today ≠ selected.

### Async-render & state pitfalls (getnote-browser, 2026-08-26)

- **Permanent-spinner bug**: never leave your ONLY post-load `renderList()` inside the
  `try` when `finally { state.loading = false }` runs afterwards — the spinner frame
  wins. Pattern that works: `let failedMsg=null; try{...}catch(e){failedMsg=e.message}
  finally{state.loading=false}; failedMsg ? renderError() : renderList();`
- **Stale-closure merge**: merging a fetched detail back into list data must be
  `Object.assign(state.notes[idx], note)` (in place), NOT `notes[idx] = {...spread}` —
  card click/download handlers captured the original object reference, so replacing
  the array slot silently gives their buttons the OLD data (downloaded MD missing
  transcript原文).
- **Playwright traps**: (1) clicking an element under an open modal overlay times out
  with "element is not visible" — close the overlay first; (2) asserting an element
  gained `.hidden` needs `{state:'attached'}` (default waits for VISIBILITY); (3) wait
  ~450ms after opening animated modals before `screenshot()` or the mid-animation
  frame reads as a fake transparency/z-index bug in vision review.
- **Keep single write_file/patch payloads < ~8K tokens** — one oversized patch stalled
  the model stream mid-call and looked like a hang to the user ("你停很久？"). Split
  big files into several smaller writes/patches.

### External API integrations (pure frontend)

When a third-party API sends `Access-Control-Allow-Origin: *`, skip any backend/proxy:
call it directly from app.js, store keys in localStorage behind a settings panel, and
verify CORS + auth with curl BEFORE writing UI code (one curl saves hours of guessing).
Known-good example: Get筆記 OpenAPI — see `references/getnote-openapi.md`; reusable
mock-API Playwright smoke harness: `templates/pw-mock-api-smoke.mjs`.
