# Schema-driven isolated upgrades

## Evidence and field mapping

Read the active release's column definitions, write payload, adapter and inventory projection; checking column labels alone misses saved fields. Read-only remote symlink resolution plus matching source hashes establishes that a local source snapshot matches the active release, not that production records satisfy that schema. Do not access production records merely to seed an acceptance demo.

Mapping columns: UI label | source collection/path | stored or derived | type | missing-value rule | filter semantics | source evidence | implemented/tested/gap.

A channel flag may be derived from inventory locations with positive onHand, not from product.category. Allocation quantity, reserved quantity and available quantity are separate values. Where the source summary names only certain warehouses, say whether additional warehouse balances are aggregated or individually covered. Explicitly distinguish image references from binary backups and existence of references from image reachability.

Use a registry to drive all business filter controls, table columns and CSV fields. Keep auxiliary quick-search/status filters outside the persisted field list. Map IDs and created/updated fields explicitly; never infer source property names solely from display labels. Historical compatibility fields must be labeled as such.

## Native select event ordering: durable regression pattern

Faulty integration:

```js
select.addEventListener('input', render); // render restores select.value from old text input
select.addEventListener('change', () => {
  textInput.value = select.value; // selection may already have been reset
  render();
});
```

Instead, commit the choice to the text/filter state before rendering. Do not attach a generic pre-commit render listener to suggestion selects. Handle manual text input separately. A real `select_option` test must assert the input value, result count and downloaded IDs, not merely the presence of options.

## Synthetic acceptance matrix

- Preserve the prior runnable delivery and source/tests before changing; record hashes.
- Construct fixtures with multiple channel memberships, nonzero reserved, zero stock, missing optional fields, hierarchical multi-tags and image references. Keep onHand totals consistent with product stock. Fixture changes require independently recalculating expected IDs/counts; do not change expectations simply to match faulty output.
- Single-channel selection alone returns the expected nonempty exact ID set; category is not required.
- Blank conditions do not filter. Multiple conditions combine with AND. Numeric/date bounds are inclusive. Cancelling a field clears both bounds or its text value.
- Suggestion values are deduplicated from the full dataset, not the filtered page. A restored alternate dataset replaces stale options rather than accumulating them.
- Export includes all matching rows, not just the visible page, and all registry business columns. Verify actual parsed CSV, BOM, escaping and formula protection.
- Zero matches remain zero; if the contract forbids empty downloads, assert the download event count does not increase and the UI explains why.
- Preserve confirmation rejection, invalid/checksum/oversize backup rejection, injected precommit failure, stale-preview conflict and recovery-backup tests.
- Run browser acceptance against the final single HTML and again against HTML extracted from the final ZIP. Use a fresh context and a versioned storage namespace; assert no page errors or external data requests.
- Save per-command return codes. A later successful print/helper command must not conceal a failed test's status.

## Session anchor (not a reusable path default)

The 2026-10-25 shop-suite v2→v3 work used `/Users/leegary/shop-suite-isolated-20261025/`, `build_v3.py`, `tests/fields-v3.test.mjs`, and `tests/fields_ui_v3.py`. It verified 29 business/derived columns plus two auxiliary filters, nine Node tests, offline safety regression and ZIP-extracted browser acceptance. The browser test caught the native-select ordering issue above. Other-warehouse reserved was not independently exposed; preserve that as a reported coverage gap, not proof that every possible inventory field was complete. Paths, release identifiers and expected fixture counts must be rediscovered for future tasks.
