# Environment Discovery Notes (Productivity Tooling)

## Scope
Reference notes from a production-discovered environment for Gmail/Calendar/task tooling and `personal-tasks` repo audits.

## Durable findings
- On macOS, broad filesystem searches can silently under-report due permission/time constraints; use bounded `find` + explicit roots first.
- `himalaya` CLI can exist while `~/.config/himalaya` is absent.
- Presence of token files in `~/.config/gmail-token` and `~/.config/google-calendar-mcp` may coexist with missing Himalaya config files.
- `gcalcli` may be missing even when calendar integration is present via scripts/token files.

## Command pattern that worked well
- Prefer explicit, depth-limited checks:
  - `python3`/`ls` against known directories
  - `find <root> -maxdepth N -type f -name 'token.json'` with targeted names
- For repo checks:
  - directory existence
  - manifest file existence
  - extension counts (`.js/.mjs/.html/.css`)

## Redaction rule
When reading token/credential JSON, always log:
- file names
- sizes
- key names
- not the secret values

## Typical decision path
1. Tool availability check → 2. credential/config check → 3. scripts/automation workspace check → 4. repo/package check → 5. next-step recommendation.

## Repo-specific signal
- `repair-website/q-villa-deploy/personal-tasks` observed as a large JS-heavy repo with tests, and may lack package manifests (`package.json` absent).
- In such cases, avoid defaulting to npm build assumptions without first confirming intended run/build entrypoint.
