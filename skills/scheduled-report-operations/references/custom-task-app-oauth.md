# Custom Firebase task app: read-only verification via OAuth/MCP

Use this reference when a scheduled report checks a custom Firebase task app that is not directly accessible through the browser session.

## Verification sequence

1. Fetch the exact task URL and record the HTTP status and content type. A hosting 404, login wall, or shell-only page proves availability/auth state—not task contents.
2. Inspect the loaded app shell only to identify the authoritative backend endpoint and auth model. Do not claim that static JavaScript reveals the user's task data.
3. If the app exposes a Streamable HTTP MCP endpoint, probe its metadata endpoints first:
   - `/.well-known/oauth-protected-resource`
   - `/.well-known/oauth-authorization-server`
4. An MCP `POST` without a bearer token may correctly return `401 invalid_token`; treat this as an authentication boundary, not as an empty task list.
5. Do not automate login, scrape private Firebase data, or invent a token in an unattended report. Report the task source as **unverified** unless an already-authorized session/token is available.
6. Keep this source separate from Google Tasks. A Google Tasks item does not prove that the custom app has the same item, and vice versa.

## Useful evidence to retain

- Exact page URL and HTTP status.
- Exact MCP endpoint and authentication response status.
- OAuth scopes offered by the protected-resource metadata.
- Whether the report actually received task records, or only established that authentication is required.

## Reporting language

Prefer: “網站可正常載入，但任務資料需要登入授權；本次無法可靠確認即將到期任務。”

Avoid: “沒有即將到期任務” when no authenticated task records were read.
