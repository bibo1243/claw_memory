# Worked Example: Onboarding "Ox Alpha" onto Hermes (2026-08-25)

User request: freedidi.com article link + "幫我在 hermes 掛上 Ox Alph".

## 1. Resolving the name

Blog name "Ox Alph" → resolved via keyless OpenRouter models API:

```
ID: stealth/ox-alpha
  name: Ox Alpha
  context: 1048576
  prompt price: 0, completion: 0
  architecture: text+image+video -> text
```

Background (from DDG result summaries): appeared ~2026-08-20, anonymous "Stealth"
provider, rumored GLM lineage, free while in stealth. 131K max output tokens.

## 2. Reading the captcha-walled article

- `curl https://www.freedidi.com/25203.html` → 200 but body is a 人机验证 wall (title: 请完成验证). Same for r.jina.ai.
- Working fallback: DuckDuckGo HTML search (`https://html.duckduckgo.com/html/?q=...` with `-A "Mozilla/5.0"`), parse `result__a` titles + `result__snippet`. The freedidi post is 零度解說 content; mirrors/summaries confirmed: "2 种白嫖方式" = (a) OpenRouter free API, (b) oxalpha.com web chat.

## 3. Web-only verdict for oxalpha.com

Inspected `/chat` HTML + `chat-app.min.js`:
- Loads `challenges.cloudflare.com/turnstile/v0/api.js` (bot protection)
- `fetch("/api/chat", {headers: {"X-CSRF-TOKEN": ...}, body: {model: g, messages}})` — session-bound CSRF, not an API
- Handles `429` with `limitExhausted` / daily-limit UI strings
- Model list hardcoded: `window.__CHAT_MODELS__ || [{id:"stealth/ox-alpha", slug:"ox-alpha", ...}]`

⇒ Web chat only; cannot be mounted into Hermes. The API path is OpenRouter.

## 4. Credential triage (the blocker)

```
hermes auth list → copilot (1, gh_cli), zai (1, GLM_API_KEY). No openrouter.
grep OPENROUTER ~/.hermes/.env → only '# OPENROUTER_API_KEY=' (commented = absent)
~/.zshrc / ~/.zprofile / env → nothing
```

Current main model: `glm-5.2` @ provider `zai` (base_url api.z.ai).

What was told to the user: free OpenRouter account →
https://openrouter.ai/settings/keys → Create Key → paste `sk-or-v1-...`.
No deposit needed since the model is $0. User confirmed they have a key and
will paste it; onboarding completes when the key arrives.

## 5. Wiring commands (for when the key lands)

```bash
# .env
OPENROUTER_API_KEY=sk-or-v1-...

hermes config set model.provider openrouter
hermes config set model.default stealth/ox-alpha
# or keep glm-5.2 default and switch per-run: hermes chat -m stealth/ox-alpha --provider openrouter

# probe
hermes chat -q "Reply with exactly OK" --provider openrouter -m stealth/ox-alpha
```

## Notes

- Stealth/free promos are temporary; record previous default (glm-5.2/zai) for rollback.
- Prompt-retention clauses reported for stealth models — don't route secrets through it.
- This session's user pattern: reads freedidi (零度解說) freebie posts and asks to mount
  the advertised model on Hermes. Expect repeats with future stealth/free models.
