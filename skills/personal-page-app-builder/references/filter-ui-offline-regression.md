# Filter UI regression and versioned offline delivery

## Worked context

An isolated shop-suite demo used eight synthetic products, two rows per page, six collections, JSON backup/restore, CSV downloads and explicitly simulated maintenance/roles. Its existing browser/offline/package contracts were retained. The transferable goal is a narrow UI change backed by regression evidence, not a redesign or migration.

## Acceptance matrix

| Area | Browser assertion |
| --- | --- |
| Optional fields | Each supported checkbox controls its associated input; cancelling an active condition removes its effect; pagination resets. |
| Free text + choices | Inputs still accept substrings; native select updates the input and rendered results through actual change handlers. |
| Choice provenance | Nonempty values are deduplicated from the entire current synthetic dataset; filtering to one product does not truncate other choices. |
| Restore refresh | Restore a valid alternate synthetic backup introducing a category/location/tag, verify new choices; restore original and verify old introduced choices disappear. Include duplicate tags to test deduplication. |
| Unchanged outputs | Compare original table/CSV header lists and full-match row counts; CSV export must not be limited to the visible page. |
| Existing behaviors | Reuse original backup, malformed-file, confirmation, stale-preview, injected-failure, recovery-download, pagination and maintenance checks. |
| Offline packaging | Launch HTML extracted from the actual versioned ZIP via file://; check downloads, page errors, request URLs and narrow viewport overflow. |

Make each new behavior fail for the expected missing-feature reason before implementing it. Preserve RED/GREEN logs and do not rewrite old acceptance assertions to accommodate a regression.

## Native select diagnostic pattern

If keyboard actions leave a select unchanged, inspect actual state before another retry:

```python
print(choice.evaluate('(e) => ({html:e.outerHTML,index:e.selectedIndex})'))
choice.click()
choice.press('Escape')
choice.select_option('飲品')
expect(page.locator('#filterCategory')).to_have_value('飲品')
expect(page.locator('#previewCount')).to_contain_text('5 筆')
```

This validates the real DOM select and downstream filtering. It does not establish native popup keyboard behavior or manual accessibility on every OS. Avoid turning an observed runner-specific popup issue into a permanent claim that browser keyboard tools are broken.

## Build and verification sequence

1. Back up files and previous HTML/ZIP under a timestamped directory with SHA-256 manifest, within user-authorized scope.
2. Retain pure model/core logic when only UI changed. Generate option nodes with textContent, including deliberately dangerous fixture strings.
3. Produce a self-contained HTML with scripts/styles embedded and no remote dependencies; preserve isolation labels and CSP/network restrictions.
4. Package a strict allowlist, e.g. `app-v2.html` plus `README.md`. All README instructions must name `app-v2.html` and `app-v2.zip`, not an old generic alias.
5. Assert archive allowlist and byte equality against the intended HTML/README; extract to a fresh temporary directory. Parameterize the acceptance URL so the same tests run against both loopback HTTP and extracted file:// HTML.
6. Run original model, browser, offline and package suites plus the new UI contract. Save real CSV/JSON downloads, screenshots and request/error logs outside the recipient ZIP.
7. Compare invariant source/limit documents to the backup, then record final artifact hashes and sizes. Do not rebuild or change packaged inputs after recording final verification without rerunning relevant checks.

For the worked shop-suite case, the unchanged backup export/import limit was 2,000,000 bytes. Preserve an app's existing symmetric byte limit; do not introduce this particular number into unrelated projects. Likewise, retaining localStorage single-write behavior does not imply database transactions or cross-tab linearizability.

## Delivery summary

Report the artifact location and exact versioned filename first, then compactly list verified behaviors and remaining limitations. Separate real mobile support from a desktop narrow-viewport check. Keep long test transcripts in evidence files rather than flooding the handoff.
