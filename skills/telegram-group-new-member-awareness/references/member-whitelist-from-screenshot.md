# Screenshot-identified Telegram member whitelist workflow

Use when an administrator identifies a member from a group-info screenshot and asks to allow that person to interact with Hermes.

## Evidence boundary

- A screenshot usually proves only a display name; it does **not** prove the numeric Telegram user ID.
- Use recent gateway authorization records when timing and target chat/DM behavior corroborate the account; this is still an inference. Where available, verify with the configured bot's read-only Telegram Bot API `getChat` and `getChatMember(chat_id, user_id)` before permission changes. Confirm the returned chat title, member status and name; never print the bot token. Telegram only guarantees querying other members if the bot is a group admin, so a failed lookup does not establish identity or absence.
- Do not derive an ID from the inviter, group chat ID, avatar text, or display-name similarity alone.
- When someone reports pressing Start or tagging the bot, separate Telegram delivery, gateway authorization, and pairing. Correlate exact screenshot times and target chat with fresh group/DM authorization logs, then check `hermes pairing list` without exposing codes or other users' IDs. The same sender ID in group and DM rejection records supports correlation but does not prove the screenshot identity if the live name differs, and never proves administrator approval. An empty pending list does not rule out delivery: the adapter may reject an update before pairing. Report the observed stage; do not change authorization without a verified administrator request.

## Minimum-scope decision

1. Inspect the installed adapter/config for a sender-scoped group allowlist.
2. If that is unavailable, explain that adding the account to `TELEGRAM_ALLOWED_USERS` is global: it permits the account's DMs as well as its group messages.
3. Apply the global entry only when that scope matches the administrator's request; never widen to `*`.

## Safe edit and activation

1. Back up the actual env/config source first, retaining restrictive permissions (normally `0600`).
2. Guard the replacement: assert exactly one current allowlist line, append only the intended numeric ID, write atomically, and verify only the allowlist line—never print bot tokens or the rest of `.env`.
3. A gateway cannot safely restart itself from a command executed inside that gateway process. Do not bypass the guard by killing the current process. Have an operator run `/restart` in Telegram or run `hermes gateway restart` from an independent shell.
4. After the restart, require a harmless test message from the newly authorized account and verify a new inbound/response record. No pre-restart log proves the updated allowlist loaded.
