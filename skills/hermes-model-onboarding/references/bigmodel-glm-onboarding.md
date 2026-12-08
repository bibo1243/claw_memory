# BigModel / Z.AI GLM model onboarding

Use this note when evaluating a newly announced GLM model for Hermes.

## Authoritative discovery

1. Read the public docs index first: `https://docs.bigmodel.cn/llms.txt`.
2. Prefer the Markdown version of a discovered page (`<page>.md`) for compact, parseable official text.
3. Verify the account-visible API model ID with the authenticated endpoint:
   ```bash
   curl -sS https://open.bigmodel.cn/api/paas/v4/models \
     -H "Authorization: Bearer $GLM_API_KEY"
   ```
4. BigModel's OpenAI-compatible base URL is:
   `https://open.bigmodel.cn/api/paas/v4/`

Do not infer availability from a console announcement alone. A model is usable only after its exact ID appears in `/models` and a live completion succeeds.

## Credential handling

Hermes uses provider `zai` with `GLM_API_KEY`. Check presence without printing the key. Avoid `source ~/.hermes/.env`: unrelated unquoted values containing spaces can break shell parsing. Parse only the requested key with Python or a dotenv parser, then pass it to the probe process.

## Live verification

Run both probes without changing the user's default model:

```bash
hermes chat -q 'Reply with exactly OK' --provider zai -m <model-id> --quiet
hermes chat -q 'Call terminal to run: printf GLM_TOOL_OK, then reply only with that output.' \
  --provider zai -m <model-id> --toolsets terminal --quiet
```

The second probe verifies real Hermes function calling, not merely text completion.

## Pricing verification

The console and pricing pages may be JavaScript shells. If rendered HTML omits prices, inspect their first-party JS bundles for the exact model name and capture:

- input/output unit prices and units;
- promotional versus regular prices;
- promotion expiry;
- cache-hit/storage pricing;
- whether an advertised Coding Plan quota is separate from pay-as-you-go API billing.

Never translate “larger Coding Plan quota” into “free API.”

## Placement decision

Classify separately:

- **Addressable:** Hermes can already call it with `--provider zai -m <id>`; no config write is needed.
- **Selectable:** suitable for manual `/model` or CLI use.
- **Fallback:** only add automatically when the user accepts its billing and reliability profile.
- **Default:** requires stronger quality/stability and cost evidence than a successful smoke test.

For a paid but inexpensive new model, the safe default is: keep it manually selectable, preserve the existing primary model, and do not add it to automatic fallback until the user explicitly accepts possible charges.

## Worked example: GLM-5.3-Flash (2026-08-27)

Official model ID: `glm-5.3-flash`.

Official public docs reported:

- 1M context and 128K maximum output;
- native image, video, file, and text input;
- streaming, Function Calling, context cache, and structured output;
- thinking cannot be disabled (`thinking.type` supports only `enabled`).

Account `/models`, a minimal completion, and a real Hermes terminal-tool call all succeeded. The official pricing page showed a temporary promotional API price distinct from regular pricing and from Coding Plan quota. Therefore the recommended placement was manual/selectable, not default or automatic fallback.

Official sources:

- https://docs.bigmodel.cn/cn/guide/start/model-overview
- https://docs.bigmodel.cn/cn/guide/models/vlm/glm-5.3-flash
- https://docs.bigmodel.cn/cn/guide/develop/openai/introduction
- https://open.bigmodel.cn/pricing
