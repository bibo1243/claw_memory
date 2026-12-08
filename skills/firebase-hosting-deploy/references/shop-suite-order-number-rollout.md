# Shop Suite order-number rollout notes

Use this when a user reports that `/shop-suite#orders` still shows a long `store-...` ID.

## Diagnosis sequence

1. Fetch the live HTML and record the exact cache-busted module URL (`storefront.js?v=...`).
2. Fetch that live module and check for `orderNumber`; do not infer deployment state from local source or release timestamps.
3. Query the production `shop_suite_orders` collection using Admin REST, returning only `id`, `createdAt`, and whether `orderNumber` exists. Never print customer PII.
4. Distinguish two cases:
   - Live frontend/backend is old: deploy the order-number frontend and the Shop Commerce callable set together.
   - The order is old and has no `orderNumber`: the compatibility rule intentionally falls back to the internal document ID. Do not backfill or rename old orders without an explicit migration decision.

## Release requirements

- New orders use `YYYYMMDD-NNN`, with the date derived from `Asia/Taipei`.
- Daily allocation must happen in the same Firestore transaction as order creation; do not use a count query.
- Repeated `requestId` returns the original order and number without consuming another sequence; a payload mismatch is rejected.
- Update every client display surface that shows an order number, including the storefront success/order list, session recovery, and allocation/admin lists. Keep `orderId` for document lookup, cancellation, status changes, and internal receipts.
- Change HTML module query strings when deploying updated ES modules, then verify the followed live response body and every touched asset with a cache-busted URL.

## Verification limits

A static Hosting preview proves the new frontend bytes are present but cannot prove a production callable response. Use the existing unit/contract tests and, when available, a Firestore Emulator concurrency test before production. Do not create a real order merely to test display behavior unless the user explicitly authorizes the side effect.
