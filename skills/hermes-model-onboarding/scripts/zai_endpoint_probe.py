#!/usr/bin/env python3
"""Probe Z.AI / Zhipu GLM endpoints with a given API key.

Finds which billing surface accepts the key for a target model:
  - metered  (/api/paas/v4, CNY balance)          vs
  - Coding-Plan (/api/coding/paas/v4, points)     on
  - global (api.z.ai)                             vs
  - China  (open.bigmodel.cn)

Usage:
  python3 zai_endpoint_probe.py <API_KEY> [--model glm-5.3-flash] [--timeout 30]
Key falls back to $GLM_API_KEY when omitted. Exits 0 iff >=1 endpoint returns 200.

Run BEFORE writing config: the winning base_url goes into the provider/pool entry.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

ENDPOINTS = [
    ("global-metered", "https://api.z.ai/api/paas/v4"),
    ("cn-metered", "https://open.bigmodel.cn/api/paas/v4"),
    ("global-coding", "https://api.z.ai/api/coding/paas/v4"),
    ("cn-coding", "https://open.bigmodel.cn/api/coding/paas/v4"),
]


def probe(name, base, key, model, timeout):
    """POST one tiny chat completion; print an OK/-- row. Returns bool."""
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 8,
        "stream": False,
    }).encode()
    req = urllib.request.Request(
        f"{base}/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            obj = json.load(resp)
        msg = (obj.get("choices") or [{}])[0].get("message", {})
        note = "reply_len=%d reasoning_len=%d" % (
            len(msg.get("content") or ""), len(msg.get("reasoning_content") or ""))
        ok = True
    except urllib.error.HTTPError as exc:
        try:
            err = json.loads(exc.read().decode("utf-8", "replace")).get("error", {})
        except Exception:
            err = {}
        ok = False
        note = "%s %s" % (err.get("code", ""), str(err.get("message", ""))[:70])
    except Exception as exc:  # network / DNS / timeout
        ok = False
        note = ("%s: %s" % (type(exc).__name__, exc))[:80]

    print("%s %-15s %s" % ("OK " if ok else "-- ", name, note))
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("key", nargs="?", default=os.environ.get("GLM_API_KEY"))
    ap.add_argument("--model", default="glm-5.3-flash")
    ap.add_argument("--timeout", type=int, default=30)
    args = ap.parse_args()
    if not args.key:
        sys.exit("error: no API key given and GLM_API_KEY is unset")

    print("probing model=%s with key ...%s\n" % (args.model, args.key[-6:]))
    hits = [name for name, base in ENDPOINTS
            if probe(name, base, args.key, args.model, args.timeout)]
    print("\nwinners:", ", ".join(hits) if hits else "NONE — key rejected everywhere")
    return 0 if hits else 1


if __name__ == "__main__":
    sys.exit(main())
