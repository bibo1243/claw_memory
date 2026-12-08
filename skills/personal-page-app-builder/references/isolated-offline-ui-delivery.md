# Isolated offline UI acceptance and packaging

## Proven example

Workspace: `/Users/leegary/shop-suite-isolated-20261025` (session example, not a default path).
The user required a usable isolated UI, `tests/browser.py` GREEN, and a delivery package—not just passing business functions.

Structure used:

```text
index.html
app/{core.mjs,fixture.mjs,ui.mjs,ui.css}
tests/{browser.py,offline.py,package.py,*.test.mjs}
build_delivery.py
README.md
ACCEPTANCE.md
delivery/{shop-suite-isolated.html,README.md,shop-suite-isolated-delivery.zip}
evidence/
original/  # immutable retained sources, never part of recipient ZIP
```

Final verified example: 7 Node tests passed, existing HTTP browser contract passed, same contract passed against direct-open HTML, and ZIP extraction/browser smoke passed. Counts are historical; rerun rather than cite as current evidence.

## Vertical acceptance workflow

1. Read existing tests and fixtures before changing the implementation. Run core and browser tests separately; preserve RED output.
2. Supply the real UI expected by the existing browser contract. Include filter controls, pagination, honest result counts, real downloads, preview/diff, explicit confirmation, errors, recovery download, and demo maintenance/role controls as needed.
3. Verify server identity before investigating UI assertions:

   ```sh
   python3 -m http.server "$PORT" --bind 127.0.0.1 --directory "$ROOT"
   ```

   Start with the managed background-process tool. Probe readiness, then assert title or a distinctive element. Do not treat a successful HEAD response as proof of the correct root. If replacing a server, inspect its PID/command and only stop the identified task-owned process.
4. Run the unmodified browser acceptance contract until GREEN. Save output and downloaded files, not just a prose success claim.
5. Build a self-contained artifact. For a tiny, controlled module graph, a deterministic build may inline CSS and combine module declarations into an IIFE after removing known static imports/exports. This is not a general JavaScript bundler: use a proper bundler for nested imports, dynamic imports, identifier collisions, import.meta, or module-scope dependencies. Guard against embedded `</script` sequences.
6. Run the same behavior against `file://`. Prefer parameterizing the test base URL. Where the existing test must remain unchanged, a narrow wrapper may substitute only base URL, evidence directory, and protocol-specific request checks. Do not remove acceptance assertions. Offline Blob URLs may have `blob:null/` or `blob:file://` origins; never allow arbitrary HTTP(S) just to make the network assertion pass.
7. Generate ZIP using only explicit recipient files. Exclude original sources, environment files, credentials, browser profiles, development logs and fixture evidence unless intentionally included.
8. Extract ZIP to a new temporary directory. Compare each extracted file with the intended delivery file, then launch that extracted HTML and exercise interactions/downloads. Inspect browser errors and network requests.
9. Run all tests after the last code/build edit; confirm bundled source matches the current modules. Keep final hashes and logs. Report exact paths, passed commands, and unverified platforms.

## Re-selecting the same file after conflict

Browsers need not fire `change` for selecting the same file twice. A stale restore preview must not remain the only plan available after the user follows “select the backup again.”

```js
let generation = 0;
input.onchange = async () => {
  const mine = ++generation;
  plan = null;
  restoreButton.disabled = true;
  const file = input.files[0];
  input.value = ''; // keep File reference; permit identical next selection
  if (!file) return;
  try {
    if (file.size > MAX_BYTES) throw Error('file size limit');
    const candidate = await store.preview(await file.text());
    if (mine !== generation) return;
    plan = candidate;
    restoreButton.disabled = false;
    renderDiff(candidate);
  } catch (error) {
    if (mine !== generation) return;
    showError(error);
  }
};
```

Preserve explicit confirmation and snapshot-conflict checks. Test: select backup → mutate → restore rejects conflict → select that SAME file → confirm → restore succeeds. Also test rapid replacement with an invalid file: an older async success must not re-enable restore.

## High-value browser assertions

- Filtered export includes all matches, not just the two visible rows; full export ignores filters.
- Read actual downloaded bytes: UTF-8 BOM, CSV escaping/newlines and formula-prefix neutralization; parse JSON and verify schema/counts/image exclusion.
- Injected pre-commit failure leaves data unchanged; stale previews reject restore; pre-restore backup captures the prior state.
- Invalid JSON disables restore. Missing confirmation rejects without mutation.
- Existing and newly opened member tabs respond to the demo maintenance switch, while demo admin remains usable.
- No page errors and no external requests, in both HTTP and file modes.
- At a narrow desktop viewport, assert `document.documentElement.scrollWidth <= innerWidth`; screenshot for layout evidence. Clearly label this simulated viewport, not real mobile-device validation.

## Honest delivery language

Use “isolated six-collection dataset backup” when appropriate, not “complete production backup.” Say whether image binary data is absent. SHA-256 detects changes but does not authenticate the file. A localStorage one-write commit with snapshot comparison is a demo mechanism, not an atomic multi-user database transaction. Demo role selectors are not permissions. `127.0.0.1` is not a public sharing URL; an independently tested single HTML is the shareable artifact. Never imply production deployment, real-device support, visual review, or security enforcement that was not exercised.
