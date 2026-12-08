# Z.AI / BigModel (智谱) on GLM models — endpoint & onboarding notes

Verified 2026-08-27 against live APIs. Context: mounting `glm-5.3-flash` onto Hermes Agent.

## Model availability

`GET https://open.bigmodel.cn/api/paas/v4/models` with a valid Bearer key returns the authoritative
list (no key → 401). On 2026-08-27 it included `glm-4.5`, `glm-4.5-air`, `glm-4.6`, `glm-4.7`,
`glm-5`, `glm-5-turbo`, `glm-5.1`, `glm-5.2`, **`glm-5.3`**, **`glm-5.3-flash`** — even though
Hermes' static picker catalog did not yet list 5.3 variants.

## GLM-5.3-Flash facts (official docs: docs.bigmodel.cn/cn/guide/models/vlm/glm-5.3-flash)

- Native multimodal (image/video/file input via `image_url` content blocks), 1M context, 128K max output.
- Function calling, streaming (+ `tool_stream`), structured output supported. OpenAI-compatible.
- `thinking.type` only supports `enabled`; recommended temp=1, top_p=0.95.
- MoE 320B total / 18B active, hybrid sparse+linear attention; positioned as cheaper/stronger than GLM-5.2.
- Pricing page embedded in open.bigmodel.cn JS bundle: intro price ~¥0.4/M in + ¥1.4/M out
  (5折 promo), standard ¥0.8/¥2.8, cache hit ¥0.115–0.23 — i.e. paid API, not free.

## Endpoint matrix and Coding Plan keys

BigModel offers several base URLs; billing model differs per path:

| Endpoint | Billing |
|---|---|
| `https://open.bigmodel.cn/api/paas/v4` | Standard prepaid balance |
| `https://api.z.ai/api/paas/v4` | Global standard balance |
| `https://open.bigmodel.cn/api/coding/paas/v4` | **Coding Plan 積分**（CN） |
| `https://api.z.ai/api/coding/paas/v4` | Coding Plan（global mirror, same points） |

Key lesson from this session: a key tied to a GLM Coding Plan subscription returns
`HTTP 429 code 1113 「余额不足或无可用资源包」` on the standard endpoints while fully working
on the coding endpoints (same request, same key). The user's console shows point quotas
(2,000 / 5h + 10,000 / week, half-price in off-peak). So "balance" errors must be cross-checked
against the coding endpoint before concluding anything.

Live probe result that session (one real key): standard endpoints → 429/1113;
both coding endpoints → HTTP 200 (`glm-5.3-flash` and `glm-5.2`).

## Wiring into Hermes Agent (v0.17.0)

Provider id: `zai` (aliases glm/z-ai/zhipu all normalize to it). Key env vars:
`GLM_API_KEY` → `ZAI_API_KEY` → `Z_AI_API_KEY`. Base URL override env: `GLM_BASE_URL`
(wins over everything). See `hermes_cli/auth.py::ZAI_ENDPOINTS` for the four probe targets
and `detect_zai_endpoint()` — Hermes auto-probes coding endpoints on first use and caches
the winner in auth.json provider state keyed by key hash.

Multi-key pool:
```bash
hermes auth add zai --type api-key --label "GLM-gary (Coding Plan)" --api-key <KEY>
```
Appends pool credential #N; `hermes auth list` verifies. **Quirk found:** manually added
pool entries got the registry-default base_url (`api.z.ai/api/paas/v4`) instead of the probed
coding endpoint → fix per-entry `base_url` in `~/.hermes/auth.json` →
`credential_pool.zai[].base_url = https://open.bigmodel.cn/api/coding/paas/v4`.

Probe after wiring:
```bash
hermes chat -q '請只回覆:OK' --provider zai -m glm-5.3-flash --quiet
```

## Making a new model visible in pickers

The `/model` picker and desktop GUI「搜尋模型」build from:
1. `_PROVIDER_MODELS["zai"]` in `hermes_cli/models.py` (static curated list)
2. quick-pick list in `hermes_cli/setup.py` (~line 96)
3. disk cache `~/.hermes/provider_models_cache.json` (TTL 3600s; only non-empty responses cached)

To surface a brand-new official model: append it to both static lists, delete the cache file,
restart GUI / fresh session. Live-API fetch merges curated-first for zai (commit 658ac1d86),
so static entries lead. Verified working: catalog returned `glm-5.3`/`glm-5.3-flash` first and
an end-to-end chat probe succeeded.
