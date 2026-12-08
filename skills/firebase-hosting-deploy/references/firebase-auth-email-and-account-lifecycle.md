# Firebase Auth email delivery and account lifecycle

Reusable runbook for the `repair-website-20251213-v2` project.

## Diagnose verification-email failures

1. Treat Firebase Hosting and Firebase Authentication as separate systems. A successful `firebase deploy --only hosting` proves only that frontend assets were released.
2. Verify the live module graph, not just the HTML:
   - `storefront.js` should call `sendEmailVerification()` for registration/resend.
   - `commerce-client.js` should call Firebase Auth SDK `sendEmailVerification(auth.currentUser)`.
3. Read the Identity Toolkit project config with an OAuth token:
   ```bash
   TOK=$(gcloud auth print-access-token)
   curl -sS -H "Authorization: Bearer $TOK" \
     -H 'X-Goog-User-Project: repair-website-20251213-v2' \
     'https://identitytoolkit.googleapis.com/admin/v2/projects/repair-website-20251213-v2/config'
   ```
   Confirm `signIn.email.enabled=true` and inspect `notification.sendEmail.method`. `DEFAULT` means Firebase's managed sender is in use; there is no separately deployed SMTP server to diagnose.
4. Interpret the UI/error path:
   - A success message means Auth accepted the send request, not that the recipient mailbox accepted delivery.
   - `auth/too-many-requests` means the Auth anti-abuse/rate limit blocked the request; stop retrying and wait for the cooldown. Check spam/junk and recipient filtering after the cooldown.
   - If the resend handler exposes raw English SDK errors, add a user-facing Chinese mapping and a cooldown; do not claim this fixes deliverability.
5. If no Auth errors appear in Cloud Logging, do not infer that delivery succeeded. Auth data-access logs may not include the actual mailbox delivery outcome.

## Verify live HTML with clean URLs

When `cleanUrls` is enabled, `/shop-suite/index.html` may return a short 301 body. Always use `curl -sSL` against `/shop-suite/` before comparing hashes or searching UI markers; otherwise a redirect stub can create a false failed-deploy diagnosis.

## Delete one Firebase Auth account safely

This is an R3 destructive operation and must be explicitly requested.

1. Preserve a minimal local export/snapshot if permitted, then perform a read-only exact-email lookup. `firebase auth:export` can be used when the Admin REST lookup endpoint is unavailable; never select by substring.
2. Confirm the exact email, unique `localId`/UID, and account state before deletion. Do not delete Firestore/shop documents unless separately requested.
3. Delete only that UID through Identity Toolkit v1:
   ```bash
   TOK=$(gcloud auth print-access-token)
   curl -sS -X POST \
     'https://identitytoolkit.googleapis.com/v1/accounts:delete' \
     -H "Authorization: Bearer $TOK" \
     -H 'X-Goog-User-Project: repair-website-20251213-v2' \
     -H 'Content-Type: application/json' \
     --data '{"localId":"<UID>","targetProjectId":"repair-website-20251213-v2"}'
   ```
4. Verify deletion with `v1/accounts:lookup` using the exact email and require zero matching users. Report Auth deletion separately from any remaining Firestore data.

## Pitfalls

- Do not equate Hosting success with email delivery success.
- Do not repeatedly click resend after `auth/too-many-requests`; repeated attempts are the condition being rate-limited.
- Do not delete by email substring, display name, or “latest user”; resolve exact email → UID first.
- Do not imply that deleting an Auth user also deletes application/Firestore records.
