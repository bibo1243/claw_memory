---
name: hermes-ollama-toolcall-diagnostic
description: Use when Hermes uses Ollama through the local proxy and a model stops after text, returns empty content, or fails to continue after tool execution. Covers the 11434-vs-11435 red/green loop, proxy conversion checks, and launchd restart verification.
argument-hint: "[model-name]"
disable-model-invocation: true
user-invocable: false
allowed-tools:
  - Read
  - Grep
  - Bash
---

# Hermes Ollama Toolcall Diagnostic

## When to use

Use this when the task involves:
- Hermes + Ollama on this Mac
- a local model such as `ornith:9b` or `ornith:35b`
- Hermes outputting text but not acting as an agent
- empty proxy responses, `finish_reason=stop`, `tool_turns=0`, or failed post-tool continuation
- suspicion that the model is not agent-capable even though multiple models show the same symptom

Do not use this for:
- generic Ollama install/download tasks with no Hermes/proxy path involved
- remote OpenAI provider debugging unrelated to `~/.hermes/ollama_native_proxy.py`

## Inputs and context to gather

1. Confirm the Hermes config and provider path:
   - `~/.hermes/config.yaml`
   - whether Hermes is using `http://127.0.0.1:11435/v1`
2. Confirm the local model exists:
   - `ollama list`
3. Confirm the proxy file and service:
   - `~/.hermes/ollama_native_proxy.py`
   - `~/Library/LaunchAgents/com.leegary.hermes-ollama-native-proxy.plist`
4. Decide the target model:
   - default to `$ARGUMENTS` if provided
   - otherwise use the model already configured in Hermes

## Procedure

1. Verify the model and Hermes config first.
   - Check `ollama list`.
   - Open `~/.hermes/config.yaml`.
   - If the task is just adding a model to Hermes, back up the config before editing.
2. Build the red/green transport loop before blaming model capability.
   - Force a minimal tool call directly against Ollama native `11434`.
   - Send the same forced tool-call request through the Hermes proxy `11435`.
   - Compare `finish_reason` and returned `message.tool_calls`.
3. Read the proxy behavior from first principles.
   - On the output side, verify the proxy preserves Ollama-native `message.tool_calls` and streaming `delta.tool_calls` when converting to OpenAI-compatible `/v1/chat/completions`.
   - On the input side, verify the proxy converts OpenAI assistant history `tool_calls[].function.arguments` from JSON string form back into dict/object form before forwarding to Ollama native `/api/chat`.
4. Reproduce the second-turn continuation, not only a single completion.
   - After a tool call, send a follow-up request containing:
     - user message
     - assistant `tool_calls`
     - tool result
   - Confirm the proxy forwards a valid continuation request.
5. Patch and restart only after the failure is proven.
   - Patch `~/.hermes/ollama_native_proxy.py` if tool calls are being dropped or arguments are not converted back.
   - Restart the proxy service with:
     - `launchctl kickstart -k gui/$(id -u)/com.leegary.hermes-ollama-native-proxy`
6. Run Hermes end to end.
   - Use a small file-creation task through Hermes CLI.
   - Verify the file really exists on disk after the run.
7. If the model remains loaded and the Mac is slow:
   - release memory with `ollama stop <model>` instead of deleting the model.

## Efficiency plan

1. Do not spend time on broad UI inspection first; compare `11434` vs `11435` immediately.
2. Use one forced tool-call payload for both ports so the diff is obvious.
3. Stop treating the model as the problem once direct `11434` returns `finish_reason=tool_calls`.
4. Do one Hermes CLI file-write proof at the end instead of many vague chat tests.

## Pitfalls and fixes

- Symptom: Hermes outputs plain text and stops.
  - Likely cause: the proxy dropped `message.tool_calls` on the way back from Ollama.
  - Fix: normalize `message.tool_calls` and `delta.tool_calls` into OpenAI-compatible output and return `finish_reason=tool_calls` when tool calls exist.

- Symptom: direct Ollama works, but Hermes proxy returns empty content or `finish_reason=stop`.
  - Likely cause: `11435` is losing tool-call metadata even though `11434` is fine.
  - Fix: patch the output conversion path in `~/.hermes/ollama_native_proxy.py`.

- Symptom: the first tool-call request works, but the second model call after tool execution fails with malformed JSON or empty stream.
  - Likely cause: assistant `tool_calls[].function.arguments` remained a JSON string instead of being converted back to an object for Ollama native `/api/chat`.
  - Fix: patch the input-history conversion path before forwarding the second request.

- Symptom: proxy logs show `BrokenPipeError`.
  - Likely cause: the client disconnected after the broken tool-flow path, but that is only a symptom.
  - Fix: keep tracing the tool-call transport and continuation path instead of stopping at the pipe error.

- Symptom: the Mac becomes sluggish after testing a large model.
  - Likely cause: the large Ollama model is still resident in memory.
  - Fix: run `ollama stop <model>` to release memory without deleting the model.

## Verification checklist

- The active Hermes config path was confirmed in `~/.hermes/config.yaml`.
- Direct `11434` and proxy `11435` were tested with the same forced tool-call payload.
- The comparison showed whether tool calls were preserved or dropped.
- Post-tool continuation was tested with assistant `tool_calls` plus tool-result history.
- If patched, `~/.hermes/ollama_native_proxy.py` was restarted through launchd.
- Hermes CLI completed a real tool-using task end to end.
- The expected output file existed on disk after the Hermes run.
