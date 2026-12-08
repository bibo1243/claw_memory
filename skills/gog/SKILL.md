---
name: gog
description: Use the already-authorized local gog CLI for Gmail, Calendar, Chat, Classroom, Drive, Contacts, People, Tasks, Sheets, Docs, Slides, Forms, and Apps Script.
---

# Google services through `gog`

Use the local `gog` CLI through Hermes' `terminal` tool. It is the preferred
Google Workspace route on this Mac because the account OAuth token is already
stored in the macOS keyring.

## Authentication

Before Google API work, run:

```bash
gog auth status --json --no-input
gog auth list --json --no-input
```

Use `--account bibo1243@gmail.com` or set `GOG_ACCOUNT=bibo1243@gmail.com`.
Do not ask for a new client-secret JSON or run `gog auth add` when the account
is already listed and the requested service is present. Only start OAuth setup
if the status/list check proves that the account or service is missing.

## Supported services

`gog` covers Gmail, Calendar, Chat, Classroom, Drive, Contacts/People, Tasks,
Sheets, Docs, Slides, Forms, and Apps Script. Google Keep and Google Groups
are Workspace-only or otherwise unavailable for this user CLI account; report
that limitation rather than claiming full coverage.

## Safe operation

- Read first and use bounded queries or date ranges.
- Use `--json --no-input` for machine-readable output.
- Before sending email, creating/updating/deleting events or files, changing
  labels, sharing, or any other write, show the exact target and proposed
  change and obtain confirmation.
- Never print, paste, or expose OAuth client secrets or refresh tokens.

## Common read commands

```bash
gog people me --json --no-input
gog calendar calendars --json --no-input
gog calendar events primary --from 2026-08-03T00:00:00+08:00 --to 2026-08-04T00:00:00+08:00 --json --no-input
gog gmail search 'newer_than:7d' --max 10 --json --no-input
gog drive ls --max 20 --json --no-input
gog contacts list --max 20 --json --no-input
gog tasks list --json --no-input
```

Use the command-specific help for Chat, Classroom, Forms, Apps Script,
Sheets, Docs, and Slides before calling them; preserve IDs and use bounded
reads.

## Account selection

Prefer an explicit account for scripts:

```bash
GOG_ACCOUNT=bibo1243@gmail.com gog calendar calendars --json --no-input
```

If a command fails with an API-not-enabled error, report the exact API and
project rather than re-authorizing. If it fails with an OAuth or permission
error, stop before any write and report the exact blocker.
