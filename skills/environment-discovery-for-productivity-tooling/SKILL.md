---
name: environment-discovery-for-productivity-tooling
title: Environment Discovery for Productivity Tooling (Mail, Calendar, Tasks)
description: >
  A class-level, reusable playbook for read-only discovery of local machine configuration,
  credentials, scripts, and repository layout when troubleshooting or integrating Gmail,
  Google Calendar, and personal task tooling.
category: software-development
tags: [environment, gmail, himalaya, google-calendar, firebase, tasks, repo-audit]
status: stable
version: 1.0
---

# Environment Discovery for Productivity Tooling (Mail, Calendar, Tasks)

## Scope
Use this skill when you need a reliable local audit for:
- Gmail/IMAP/CLI tooling (`himalaya`, token-backed integrations)
- Google Calendar integrations (`google-calendar-mcp`, custom scripts, API tokens)
- Personal-task style web repos (e.g., `personal-tasks`) with Firebase/Firestore integrations
- Validation before any read-write automation against mail/calendar/task data

This skill is intentionally **read-first**: confirm environment shape first, then choose the safest integration path.

## Trigger
- User asks for email/calendar/task configuration discovery
- You need to verify which credentials and scripts are present before querying live APIs
- You need to diagnose why a mail/calendar workflow is not using expected config

## Preconditions
- Run in shell-capable environment with stable filesystem access.
- Assume no local config path is visible from the current workspace.
- Do not assume missing output means absence (command output can be truncated or permission-restricted).

## Procedure

### 1) Discover tool availability
1. Check installed binaries and note paths:
   - `himalaya`, `gcalcli`, `calendar`, `gh`, `node`, `python3`
2. Record hit/miss matrix. Example:
   - found: `himalaya`, `calendar`, `gh`, `node`, `python3`
   - missing: `gcalcli`
3. Choose a fallback route if missing (script-based APIs / alternate wrappers).

### 2) Confirm canonical config and credential locations
Inspect config roots first before wide scans:
- `~/.config/gmail-token/`
- `~/.config/google-calendar-mcp/`
- `~/.config/firebase/`
- `~/.config/gcloud/`
- `~/.config/himalaya/` and/or `~/.himalaya/`

For each discovered file:
- verify existence and size
- read only for structural keys (never expose secrets in logs)

Common files to locate:
- `token.json` (gmail-token)
- `tokens.json` (google-calendar-mcp)
- `*_application_default_credentials.json`
- Firebase service/account JSON files
- `gcloud/{application_default_credentials.json,access_tokens.db,credentials.db}`

### 3) Check tool-specific scripts workspace (if present)
In Hermes/OpenClaw style layouts, inspect:
- `~/.openclaw/workspace/skills/google-calendar/`
- `~/.openclaw/workspace/skills/google-calendar/scripts/`
- scripts such as `google_calendar.py`, `list_upcoming.py`, `notion_list_tasks.py`
- read their argument/env variable requirements before executing.

### 4) Repository validation for `personal-tasks`/mail-task apps
For target repo paths:
1. Verify directory exists.
2. Check package metadata: `package.json`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`.
3. If all are missing, treat project as static/fixture-heavy, not regular npm package root.
4. Produce extension inventory (`.js`, `.mjs`, `.css`, `.html`, `.svg`, test files).
5. Confirm presence of expected front-end entry points:
   - `index.html`, `manifest.webmanifest`, `firebase-messaging-sw.js`, service/config files.

### 5) Map repository scale and hotspots
- Count JS modules and identify task/calendar app hotspots (e.g., files under `personal-tasks/`, `calendar/`).
- Record whether repo is test-heavy (`*.browser.test.mjs`, `*.contract.test.mjs`, `*.test.mjs`) to infer expected workflow.

### 6) Synthesize output
Produce a concise audit with:
- binaries found/missing
- credential/token files found and role
- himalaya config status
- task-repo structure status
- recommended next action
  - continue with API script path
  - or inspect credential injection + env var strategy first

## Pitfalls and anti-patterns
- Broad searches can fail under permission-restricted macOS paths and appear “empty.” Prefer explicit roots.
- “No himalaya config file” does **not** imply no Gmail integration; token-backed paths can still be present.
- Do not leave sensitive values in summary output (`client_secret`, `refresh_token`, `access_token`, API keys).
- Missing package manifests in `personal-tasks` can indicate prebuilt/test repo; avoid forcing npm build workflows.

## Verification checklist
By the end of the pass, ensure you have at least:
1. Tool availability matrix
2. Config/token directory existence check
3. Credential file presence + non-sensitive metadata
4. `personal-tasks` inventory (file counts, presence of JS entry files)
5. Clear follow-up decision for next non-destructive action

## Reference assets
- `references/environment-discovery-notes.md` for session-level command/output patterns and redacted examples.

## Output format (example)
- **Result:** `<short status>`
- **Findings:** `<bulleted, evidence-backed findings>`
- **Risks:** `<missing config / ambiguous auth source>`
- **Next step:** `<explicit one action>`

