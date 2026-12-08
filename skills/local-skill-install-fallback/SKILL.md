---
name: local-skill-install-fallback
description: Use when Gary asks to install a named skill/repo locally, compare skill roots, or continue after a registry/installer failure. Covers Codex/Hermes/workspace-local roots, Skills.sh fallback, direct SKILL.md install, and post-install verification.
argument-hint: "[skill-or-repo]"
disable-model-invocation: true
user-invocable: false
allowed-tools:
  - Read
  - Grep
  - Bash
---

# Local Skill Install Fallback

## When to use

Use this when the task involves:
- `裝此skill`, `請裝這個 skill`, or a direct GitHub skill/repo install request
- `安裝這個skill` with a local zip file path
- `確認以下skill，還沒裝的補裝上去`
- checking `codex的技能放在哪個資料夾裡`
- comparing installed vs source skills across Codex, Hermes, or workspace-local roots
- Codex plugin or local marketplace installs such as `superpowers` or `claude-mem`
- CLI + MCP + skills bundles such as `GitNexus` or `Agent-Reach`
- recovering from failed ClawHub / generic installer / registry access

Do not use this for:
- editing the internals of a skill after it is already installed
- generic package-manager installs unrelated to agent skills

## Inputs and context to gather

1. Identify the requested install source:
   - GitHub repo, Skills.sh package, or existing local skill folder
2. Inspect the real local skill roots that matter for this run:
   - `~/.codex/skills`
   - `~/.codex/skills/.system` when system helpers matter
   - `~/.agents/skills`
   - `~/.hermes/skills`
   - workspace-shared roots such as `gaa_all/.agent/skills` when the current project uses a shared skill tree
   - workspace-local `.agents/skills` if the task is explicitly local to the current project
3. Check whether the user wants:
   - installation only
   - installation plus explanation/demo
   - diffing installed vs source skills
4. If Hermes verification is needed, prepare `/Users/leegary/.hermes/hermes-agent/venv/bin/python`.

## Procedure

1. Resolve the target root before installing.
   - For Codex-local installs, default to `~/.codex/skills`.
   - For Hermes sync questions, verify `~/.hermes/skills` and `~/.hermes/skills/imported`.
   - For this user's Gaa shared workspace, check whether `gaa_all/.agent/skills` is the intended shared destination.
   - For workspace-local installs, confirm whether `.agents/skills` inside the current workspace is the intended destination.
2. Try the normal install path that matches the source.
   - Skills.sh package: use `npx skills find ...` then `npx skills add <package>`.
   - Codex plugin package: use `codex plugin add <plugin>@<marketplace-or-source>`.
   - GitHub skill with a reliable local installer: try the existing installer flow first.
   - Local zip skill: inspect with `unzip -l` first, confirm the top-level folder and expected files, then extract into the confirmed target root.
   - CLI bundle with setup step: install the CLI first, then run its setup/doctor command before claiming success.
3. If the generic installer stalls or registry access is blocked, pivot quickly.
   - GitHub-backed skill fallback:
     - download `SKILL.md` directly into the target skill folder
     - run the repo's official installer if it exists and is needed for binaries or extra roots
   - Plugin marketplace fallback:
     - if the repo ships a plugin payload but not a directly addable marketplace source, mirror it into a local marketplace root under `~/.codex/local-marketplaces/<name>/.agents/plugins/marketplace.json`
     - add/install from that local marketplace instead of forcing a raw repo URL
   - ClawHub/registry failure fallback:
     - stop retrying once TLS/DNS/filter failure is clear
     - switch to Skills.sh search/install
4. Separate installable items from reference-only items.
   - If the list mixes GitHub repos with docs/articles, mark plain docs as non-installable and do not attempt to install them.
5. Verify the install from disk and from the relevant runtime.
   - Confirm the expected `SKILL.md` exists in the target root.
   - If the workspace requires a specific document language, verify the installed files were normalized accordingly.
   - If a binary is part of the install, check its version or help output.
   - If a plugin is part of the install, confirm it appears in `codex plugin list` as enabled.
   - If the tool exposes a `setup` or `doctor` command, run it and capture the final usable state.
   - If Hermes is in scope, verify using `/Users/leegary/.hermes/hermes-agent/venv/bin/python`.
6. If the user asked what the skill can do, show a live minimal demo.
   - Prefer one or two concrete artifacts or command readbacks over a feature list.
7. Record any multi-root side effects.
   - Some installers copy into multiple agent roots automatically; verify the actual paths instead of assuming.

## Efficiency plan

1. Start with actual on-disk roots and the requested install source; do not browse unrelated skill trees.
2. Stop retrying a broken registry once the failure mode is established (`fetch failed`, TLS mismatch, DNS block page).
3. Prefer direct verification:
   - `SKILL.md` exists
   - binary version/help works
   - plugin shows as enabled
   - setup/doctor output confirms usable channels
   - runtime-specific listing/import succeeds
4. If the user asked for a demo, keep it small and read it back immediately.

## Pitfalls and fixes

- Symptom: the generic installer hangs with no useful output.
  - Likely cause: remote fetch path stalled.
  - Fix: install `SKILL.md` directly and use the repo's own installer if available.

- Symptom: ClawHub install/search keeps failing.
  - Likely cause: TLS mismatch or local DNS filtering.
  - Fix: switch to Skills.sh discovery/install instead of repeated retries.

- Symptom: Hermes verification fails with `ModuleNotFoundError: No module named 'yaml'`.
  - Likely cause: system Python was used.
  - Fix: run Hermes checks with `/Users/leegary/.hermes/hermes-agent/venv/bin/python`.

- Symptom: a skill appears missing even though the user says it is installed.
  - Likely cause: the wrong root was checked.
  - Fix: compare `~/.codex/skills`, `~/.agents/skills`, `~/.hermes/skills`, workspace-shared roots like `gaa_all/.agent/skills`, and any workspace-local `.agents/skills`.

- Symptom: the workspace requires Traditional Chinese skill docs, but the source archive is Simplified Chinese.
  - Likely cause: the install copied source files verbatim.
  - Fix: normalize the installed docs to Traditional Chinese before calling the install complete; if `opencc` is unavailable, rewrite manually.

- Symptom: a plugin repo does not install cleanly from its URL.
  - Likely cause: Codex expects a marketplace manifest, not a raw repo.
  - Fix: build a local marketplace manifest under `~/.codex/local-marketplaces/...` and install from there.

- Symptom: `agent-reach doctor` still shows Exa/full-web search unavailable after install.
  - Likely cause: `mcporter` is missing or its config was written to the wrong scope.
  - Fix: install `mcporter`, then run `mcporter config add exa https://mcp.exa.ai/mcp --scope home`.

- Symptom: the config file lands inside the current workspace.
  - Likely cause: a CLI defaulted to local scope.
  - Fix: rerun the config step with the tool's home/global scope flag and remove the stray workspace config if it was created only by mistake.

- Symptom: the requested list includes a URL that is only an article.
  - Likely cause: installability was not classified first.
  - Fix: report it as non-installable and continue with the real packages.

- Symptom: zsh-based helper scripts fail unexpectedly.
  - Likely cause: reserved/read-only variable names such as `status`, or unquoted glob characters.
  - Fix: rename shell variables and quote bracketed selector paths.

- Symptom: a demo proves nothing beyond file creation.
  - Likely cause: the artifact was not read back.
  - Fix: do immediate readback/JSON verification on the created file or skill command.

## Verification checklist

- The intended install root was confirmed from actual local paths.
- The requested sources were classified into installable vs reference-only before action.
- The install path matched the source type (Skills.sh, GitHub, or local copy).
- Plugin installs were verified through `codex plugin list` or equivalent when applicable.
- Any installer/registry failure mode was identified before pivoting.
- The installed `SKILL.md` exists where the user will actually use it.
- Any binary/tool that came with the skill was verified with version/help or equivalent.
- Any required post-install `setup` / `doctor` output was checked before calling the tool usable.
- If Hermes was involved, verification used the Hermes venv interpreter.
- If a demo was requested, at least one live artifact or command readback proved the install works.
