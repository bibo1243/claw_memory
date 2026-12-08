---
name: gemini-cli
description: "Delegate tasks to Google Gemini CLI (headless gemini -p)."
version: 1.0.0
author: Hermes Agent (local, added 2026-12-04)
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [Coding-Agent, Gemini, Google, Code-Review, Research]
    related_skills: [grok, codex, claude-code, hermes-agent]
---

# Gemini CLI

Delegate tasks to Google's [Gemini CLI](https://github.com/google-gemini/gemini-cli)
(`gemini` command, npm package `@google/gemini-cli`) through the Hermes `terminal` tool.
Sibling of the `codex`, `claude-code` and `grok` skills.

## When to use

- A second opinion or code review from a Gemini model
- Large-context reading/summarising of a repo or document set
- One-shot coding or research tasks you want Gemini to do

## Prerequisites

- Installed: `npm install -g @google/gemini-cli` (no sudo; use the machine's existing Node/npm)
- Check: `gemini --version`
- **Auth is NOT handled by Hermes.** Gemini CLI needs ONE of:
  - `GEMINI_API_KEY` (Google AI Studio key) in the environment, or
  - `GOOGLE_GENAI_USE_VERTEXAI=true` plus Vertex credentials, or
  - `GOOGLE_GENAI_USE_GCA=true` (Google account login; note Google has stopped
    supporting this path for personal "Code Assist for individuals" accounts and
    points users to Antigravity — see the `antigravity-cli` optional skill).
- Never print or echo the key. Do not read other tools' credential files.
- Smoke test: `gemini -p "Reply with exactly: OK"`

## One-shot (headless) — preferred

```
terminal(command="gemini -p 'Review src/auth.py for bugs'", workdir="/path/to/project", timeout=180)
```

Useful flags:

| Flag | Effect |
|------|--------|
| `-p "prompt"` | Non-interactive one-shot, prints answer and exits |
| `-m <model>` | Pick a model (see `gemini --list-models`) |
| `-o json` / `-o stream-json` | Structured output for parsing |
| `--approval-mode plan` | Read-only planning, no edits |
| `--approval-mode auto_edit` | Auto-approve file edits only |
| `-y` / `--approval-mode yolo` | Auto-approve all tools (dangerous; only in throwaway dirs) |
| `--include-directories a,b` | Add extra directories to the workspace |
| `--skip-trust` | Trust the current workspace for this run (needed in untrusted dirs) |

Pipe context in: `cat file.txt | gemini -p "Summarise this"`.

## Rules

1. Default to read-only (`--approval-mode plan`) unless the user asked for edits.
2. Run in the project dir (`workdir=`), keep prompts self-contained.
3. Set a `timeout` (Gemini can be slow); use `background=true` for long tasks.
4. If you see `API key not valid`, `Please set an Auth method`, or `IneligibleTierError`,
   stop and tell the user auth must be fixed — do not hunt for keys.
5. Report what Gemini changed or concluded, and what is left.
