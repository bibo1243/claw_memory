#!/usr/bin/env python3
"""Ask TypeSafe Jev (System One) a structured decision question.

Reads TYPESAFE_API_KEY from env, or falls back to ~/.hermes/.env.

Usage examples:
  # Noul (yes/no + probability)
  jev_ask.py --state "客戶說系統掛了沒辦法結帳" --noul urgent="這則訊息緊急嗎？"

  # Choice (pick one option + probability distribution)
  jev_ask.py --state "我的付款失敗三天了" \
    --choice 'department=該轉給哪個團隊？|billing=付款、發票、退款|technical=錯誤、中斷、整合|sales=價格、升級、新帳號'

  # Score (rate against ordered levels)
  jev_ask.py --state "你們到底會不會修啊！！" \
    --score 'frustration=客戶有多生氣？|0=冷靜陳述事實|1=生氣但克制|2=非常憤怒、強烈字眼'

  # Mix multiple questions in one call (fan-out shares one state read)
  jev_ask.py --state-file msg.txt --noul urgent="緊急嗎" --choice 'department=...' --score 'mood=...'

  # Raw JSON passthrough (full control, matches POST /v1/systemone body)
  jev_ask.py --json '{"state":"...","model":"jev-latest","questions":{...}}'
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

API_URL = "https://api.typesafe.ai/v1/systemone"
DEFAULT_MODEL = "jev-latest"


def load_key():
    key = os.environ.get("TYPESAFE_API_KEY")
    if key:
        return key
    env_path = os.path.expanduser("~/.hermes/.env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line.startswith("TYPESAFE_API_KEY="):
                    return line.split("=", 1)[1].strip()
    sys.exit("ERROR: TYPESAFE_API_KEY not found in env or ~/.hermes/.env")


def parse_spec(spec):
    """Parse 'name=instructions|opt1=desc1|opt2=desc2' or 'name=q|lvl0|lvl1|...'."""
    name, rest = spec.split("=", 1)
    parts = rest.split("|")
    return name.strip(), parts[0].strip(), parts[1:]


def build_question(qtype, spec):
    name, instructions, rest = parse_spec(spec)
    q = {"type": qtype, "instructions": instructions}
    if qtype == "choice":
        if not rest:
            sys.exit(f"ERROR: choice '{name}' needs options: name=question|opt=desc|...")
        q["criteria"] = {}
        for opt in rest:
            if "=" in opt:
                k, v = opt.split("=", 1)
                q["criteria"][k.strip()] = v.strip()
            else:
                q["criteria"][opt.strip()] = None
    elif qtype == "score":
        if not rest:
            sys.exit(f"ERROR: score '{name}' needs levels: name=question|level0|level1|...")
        q["criteria"] = rest
    elif qtype == "noul":
        if rest:
            q["criteria"] = {"true": rest[0], "false": rest[1] if len(rest) > 1 else ""}
    return name, q


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--state", help="Text (or JSON string) to evaluate")
    ap.add_argument("--state-file", help="Read state from file")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--noul", action="append", default=[], metavar='NAME="question[|yes-desc|no-desc]"')
    ap.add_argument("--choice", action="append", default=[], metavar='NAME="question|opt=desc|..."')
    ap.add_argument("--score", action="append", default=[], metavar='NAME="question|lvl0|lvl1|..."')
    ap.add_argument("--json", help="Raw request body JSON (overrides other flags)")
    args = ap.parse_args()

    if args.json:
        body = json.loads(args.json)
    else:
        if args.state_file:
            with open(args.state_file) as f:
                state = f.read()
        elif args.state:
            state = args.state
        else:
            sys.exit("ERROR: need --state, --state-file, or --json")
        try:
            state = json.loads(state)
        except (json.JSONDecodeError, TypeError):
            pass  # plain text
        questions = {}
        for spec in args.noul:
            n, q = build_question("noul", spec)
            questions[n] = q
        for spec in args.choice:
            n, q = build_question("choice", spec)
            questions[n] = q
        for spec in args.score:
            n, q = build_question("score", spec)
            questions[n] = q
        if not questions:
            sys.exit("ERROR: need at least one --noul/--choice/--score question")
        body = {"state": state, "model": args.model, "questions": questions}

    req = urllib.request.Request(
        API_URL,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {load_key()}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")

    print(f"model: {result.get('model')}", file=sys.stderr)
    print(json.dumps(result.get("answers", {}), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
