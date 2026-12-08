---
name: hermes-model-onboarding
description: Mount a new or free model onto Hermes Agent — identify the exact model from vague or blog-sourced names, verify IDs/pricing via the keyless OpenRouter models API, check credential availability before promising anything, distinguish API-usable offers from web-chat-only pages, wire the provider, and verify with a live probe. Use when the user asks to add / 掛上 / switch to a model they read about (freedidi 零度解說 posts, OpenRouter stealth models like Ox Alpha, new free tiers, "白嫖" freebie guides).
---

# Hermes Model Onboarding

Use this skill when the user wants a new model hooked into Hermes ("幫我在 hermes 掛上 X"), typically after reading about a free model on a blog. The job is done when the model is wired into config, credentials exist, and a minimal live prompt succeeds — not when the model is merely identified.

For diagnosing a model/provider that is already configured but failing, use `llm-provider-troubleshooting` instead; the two skills are complementary (onboarding = install path, troubleshooting = repair path).

## Core workflow

0. **Distinguish “available” from “needs adding.”** A newly announced model may already be addressable through an existing provider credential even if it is not in the current default/fallback config. Probe it with explicit `--provider` and `-m` first. If that works, describe it as already usable/selectable; do not write config merely to make “add” sound completed. Treat these as separate decisions: addressable → manually selectable → automatic fallback → default. Paid models should not enter automatic fallback without the user's acceptance of possible charges.

1. **Resolve the vague name to an exact model ID before anything else.**
   Blog names ("Ox Alph", "Ox Alpha") are marketing names. The authoritative source is the keyless OpenRouter models API — no key required to enumerate:
   ```bash
   curl -sL https://openrouter.ai/api/v1/models | python3 -c "
   import sys, json
   for m in json.load(sys.stdin).get('data', []):
       if 'ox' in m.get('id','').lower() or 'ox' in m.get('name','').lower():
           print(m['id'], m.get('context_length'), m.get('pricing'), m.get('architecture'))
   "
   ```
   Record: exact `id`, `context_length`, `pricing.prompt/completion`, and input/output modality.
   Example hit: `stealth/ox-alpha` — 1,048,576 ctx, text+image+video input, $0 pricing.

2. **Read the source article even when it is captcha-walled.**
   freedidi.com (零度解說) and similar blogs serve a human-verification wall to curl, and r.jina.ai is often blocked too. Fallback that works: DuckDuckGo HTML endpoint with a browser UA, then parse `result__a` / `result__snippet`:
   ```bash
   curl -sL "https://html.duckduckgo.com/html/?q=<keywords>" -A "Mozilla/5.0" | python3 -c "..."
   ```
   Mirror sites and summaries usually carry the model ID and the "how to get it free" steps within the top results.

3. **Triage credentials BEFORE telling the user what's possible.**
   ```bash
   hermes auth list                      # pooled credentials per provider
   grep -n "OPENROUTER" ~/.hermes/.env   # NOTE: commented '# OPENROUTER_API_KEY=' means ABSENT
   ```
   Also check shell rc files / env if a key might live outside Hermes. If no key exists, say exactly what's needed (e.g. free OpenRouter account → https://openrouter.ai/settings/keys → Create Key → `sk-or-v1-...`) and that $0-priced models need no deposit. Do not claim the model is mounted until a key is in place.

4. **Classify the "free" offer: API-usable vs web-chat-only.**
   Many free-model sites (e.g. oxalpha.com) are browser chat only. Quick check without a browser: fetch the chat page, list its `<script src>`s, fetch the app JS bundle, and grep for:
   - `challenges.cloudflare.com/turnstile` → bot-protected web flow
   - `X-CSRF-TOKEN` header + session-bound POST `/api/chat` → no stable API
   - `429` / daily-limit handling strings → metered per-browser, not per-key
   Any of these ⇒ web-only; tell the user it cannot be mounted into Hermes and route them to the API path (usually OpenRouter) instead.

5. **Wire the provider.**
   ```bash
   # 1. put the key in ~/.hermes/.env
   OPENROUTER_API_KEY=sk-or-v1-...
   # 2. point Hermes at it
   hermes config set model.provider openrouter
   hermes config set model.default stealth/ox-alpha
   ```
   Or use `hermes model` / in-session `/model` for interactive switching. Prefer keeping the previous default noted so it can be restored (`hermes config` output before editing = rollback record).

6. **Restart the surface that consumes the config, then probe live.**
   - CLI: new session. Gateway: `hermes gateway restart`.
   - Minimal probe: `hermes chat -q "Reply with exactly OK" --provider openrouter -m stealth/ox-alpha`
   - Only declare success after a real completion returns.

## Subscription-plan keys (Coding Plan pattern)

Some "free-ish" offerings are subscription quotas (points), not prepaid balance or public free tiers — e.g. 智谱 GLM Coding Plan（積分 2,000／5 小時 ＋ 10,000／週，離峰時段扣半價積分）. Consequences for onboarding:

1. Don't conclude a key is dead from a balance-style error. BigModel 429 code `1113 余额不足或无可用资源包` on every standard `/api/paas/v4` request coexists with untouched quota on `/api/coding/paas/v4`. Test the endpoint matrix with the real key (see `references/zai-glm-bigmodel.md`): 401 = bad key, 429/plan-error = wrong endpoint.
2. Point credentials at the plan endpoint: env `GLM_BASE_URL` overrides everything for the zai provider; otherwise Hermes auto-probes (`detect_zai_endpoint()` covers coding-cn / coding-global), or fix the pool entry's `base_url` in `~/.hermes/auth.json` directly.
3. Multiple keys = pool, not overwrite: `hermes auth add zai --type api-key --label NAME --api-key KEY` appends credential #N with automatic rotation. Confirm with `hermes auth list`.

## Pitfalls

- **Blog display name ≠ model ID.** Always resolve through the models API; e.g. "Ox Alpha" → `stealth/ox-alpha` (the `stealth/` prefix marks an anonymous provider).
- **Subscription/Coding-Plan keys look "unfunded" on metered endpoints.** Zhipu/Z.AI GLM plan keys return `HTTP 429 code 1113 余额不足或无可用资源包` on standard `/api/paas/v4` while working fine on the Coding-Plan endpoint `/api/coding/paas/v4` (global `api.z.ai` / CN `open.bigmodel.cn`). Before declaring a GLM key dead or telling the user to recharge, probe ALL endpoint variants — `scripts/zai_endpoint_probe.py`; full matrix + fix recipe: `references/zai-glm-coding-plan-endpoints.md`.
- **`hermes auth add zai` entries land with a default base_url.** Manually added pool credentials get `https://api.z.ai/api/paas/v4` regardless of the key's real home (only env-sourced keys get the startup `ZAI_ENDPOINTS` probe/cache in `hermes_cli/auth.py`). After adding, inspect `credential_pool.zai[]` in `~/.hermes/auth.json` and patch each entry's `base_url` to the endpoint verified by probing.
- **Commented env lines look like configured keys.** `# OPENROUTER_API_KEY=` in `.env` means nothing is set. Grep for active lines, and cross-check `hermes auth list`.
- **Free-on-website ≠ free-via-API.** Verify the API path's pricing fields; the web chat may be free while the API is not (or may not exist).
- **`:free` suffixed models vs zero-priced stealth models.** `:free` variants carry daily request caps (higher caps if the account holds a small balance); a stealth model priced `0/0` is unmetered while the promo lasts — check which one you actually resolved.
- **Stealth/free promo models are temporary.** They can be withdrawn or start billing without notice; note the previous default model before switching, and never make a stealth model the only configured path.
- **Privacy caveat:** stealth models' terms have included prompt-retention clauses. Avoid routing sensitive personal/credential material through them.
- **Do not promise delivery from a cron/TUI origin for follow-ups** — in the desktop TUI, cron output is local-only. Irrelevant here unless scheduling verification jobs.
- **Valid key ≠ usable billing path.** Subscription-quota credentials (GLM Coding Plan, Kimi Code, …) often work ONLY on dedicated plan endpoints; see "Subscription-plan keys" above.
- **`hermes auth add` pool entries can carry a wrong base_url.** Manually added api-key credentials get the provider-registry default URL instead of a probed one — verify/fix `credential_pool.<provider>[].base_url` in `~/.hermes/auth.json` per key, or rotation causes intermittent failures.
- **Model pickers read static catalogs + a 1h disk cache, not just the live API.** Desktop GUI「搜尋模型」builds its list from `_PROVIDER_MODELS[provider]` in `hermes_cli/models.py` (+ quick list in `hermes_cli/setup.py`) merged with `~/.hermes/provider_models_cache.json` (TTL 3600s). A brand-new official model stays invisible until you append it to the static catalog, delete the cache file, and start a fresh session/restart the GUI.
- **CLI success isn't user-visible success.** A passing CLI probe does not guarantee the model appears where the user looks (GUI model search). Finish verification on the surface the user actually uses, and have them confirm visually.

## Verification checklist

- Exact model ID resolved from the provider's authoritative models API (not guessed from an announcement)
- Source announcement/docs read (via DDG fallback if captcha-walled; use provider `llms.txt`/Markdown docs when available)
- Credential state checked without exposing or broadly shell-sourcing the secrets file
- API billing distinguished from subscriptions, promotional quotas, and web-chat offers
- A minimal live completion succeeded
- A real Hermes tool call succeeded when the model is intended for agent use
- Placement decision made explicitly: manual/selectable, fallback, or default
- Config written only if placement actually requires it; previous default recorded before any write
- Session/gateway restarted after config changes and the configured route re-probed

## References

- `references/openrouter-stealth-models.md` — worked example (Ox Alpha onboarding, 2026-08): exact IDs, freedidi captcha workaround, oxalpha.com web-only verdict, credential triage output, and the wiring commands.
- `references/zai-glm-bigmodel.md` — Z.AI/BigModel notes (2026-08): glm-5.3-flash mount, Coding Plan 積分 vs standard balance endpoint matrix, multi-key pool + base_url fix in auth.json, making new models appear in the GUI picker.
- `references/zai-glm-coding-plan-endpoints.md` — Zhipu/Z.AI GLM endpoint matrix (metered vs Coding Plan, global vs CN), 429 code-1113 signature, auth.json base_url repair for manually added pool keys, worked example (2026-08-27, glm-5.3-flash).
- `scripts/zai_endpoint_probe.py` — run BEFORE wiring config: prints which of the 4 GLM endpoints accept a given key/model, so you pick the correct base_url on the first try.
- `references/bigmodel-glm-onboarding.md` — BigModel/Z.AI discovery via `llms.txt` + authenticated `/models`, safe credential parsing, official-pricing extraction from first-party JS shells, live completion/tool-call probes, and default-vs-fallback placement rules.
