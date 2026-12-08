# Z.AI / Zhipu (GLM) Endpoint Matrix & Coding-Plan Keys

Context date: 2026-08-27, verified live. Trap: a GLM key can be perfectly valid and hold active quota yet fail with "insufficient balance" — because you hit the wrong billing surface.

## Endpoint matrix

| id | base_url | billing type |
|---|---|---|
| global-metered | `https://api.z.ai/api/paas/v4` | pay-per-token (CNY balance / resource packs) |
| cn-metered | `https://open.bigmodel.cn/api/paas/v4` | pay-per-token |
| global-coding | `https://api.z.ai/api/coding/paas/v4` | GLM Coding Plan (points quota) |
| cn-coding | `https://open.bigmodel.cn/api/coding/paas/v4` | GLM Coding Plan |

Chat wire is OpenAI-compatible (`POST {base}/chat/completions`, Bearer key) on all four.

## Error signature: 429 / code 1113

```json
{"error":{"code":"1113","message":"余额不足或无可用资源包,请充值。"}}
```

- English variant: "Insufficient balance or no resource package. Please recharge"
- Meaning: THIS endpoint has no payable resource for this key — NOT that the key is invalid.
- A key holding live Coding-Plan points still gets 1113 on `/paas/v4`, and vice versa. Diagnosis = probe all four, see which return 200.

## Quota semantics (Coding Plan accounts)

Console 用量统计 shows points-per-window quotas (observed 2026-08-27: 5-hour window e.g. 2,000 pts + weekly cap e.g. 10,000 pts; off-peak incl. weekends costs 50%). Points ≠ CNY. "请充值" messages are noise for plan-only accounts.

## Model notes (snapshot 2026-08-27)

- `glm-5.3-flash`: native multimodal (image/video/file), 1M ctx / 128K max output, `thinking.type` only supports enabled (thinking cannot be disabled — expect nonempty `reasoning_content` and often empty `content` on tiny `max_tokens`), Function Calling + streaming supported.
- Model catalog requires auth: `GET /api/paas/v4/models` with `Authorization: Bearer <key>` lists IDs (no auth → 401).

## Mounting recipe (second/third key on the same provider)

1. **Probe first** — `python3 <skill_dir>/scripts/zai_endpoint_probe.py <KEY> --model glm-5.3-flash`. Pick the base_url(s) that return OK.
2. Add to pool: `hermes auth add zai --type api-key --label "<name>" --api-key "<KEY>"` → becomes pool entry #N, rotates automatically.
3. **Fix the default base_url**: manual entries are saved with `https://api.z.ai/api/paas/v4`. Edit `~/.hermes/auth.json` → `credential_pool.zai[]` → match the entry `id`, set `base_url` to the probed winner (CN keys usually need `open.bigmodel.cn/api/coding/paas/v4`).
4. Env-sourced keys differ: `_resolve_zai_base_url()` in `hermes_cli/auth.py` probes all four endpoints for the env key and caches per-key-hash in provider state; `GLM_BASE_URL` env var overrides everything outright.
5. Smoke test end-to-end: `hermes chat -q 'ping' --provider zai -m glm-5.3-flash --quiet`.

Note: Hermes' startup probe list (`ZAI_ENDPOINTS`) stops at older model IDs (glm-5, glm-5.2, glm-5.1, glm-5v-turbo, glm-4.7) — always re-probe with your actual target model before trusting detection.

## Worked example (2026-08-27, Gary)

Both real keys (`b002…CD42` named GLM-gary, `841c…w2GA` named hermes) are Coding-Plan-only:
- Standard endpoints (both hosts) → 429/1113 despite remaining weekly points (initially misdiagnosed as "account unfunded").
- Pool state after fix: env key cached at `api.z.ai/api/coding/paas/v4`, manual key patched to `open.bigmodel.cn/api/coding/paas/v4`.
- Both return 200 on `glm-5.3-flash` and `glm-5.2`; final Hermes smoke test replied correctly.
