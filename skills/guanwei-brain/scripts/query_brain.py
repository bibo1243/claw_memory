#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "references"
INDEX = REF / "decision-index.jsonl"


def load_records() -> list[dict]:
    if not INDEX.exists():
        return []
    records: list[dict] = []
    for line in INDEX.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def match(record: dict, query: str, topic: str | None, date: str | None, status: str | None) -> bool:
    if topic and record.get("topic") != topic:
        return False
    if date and record.get("date") != date:
        return False
    if status and record.get("status") != status:
        return False
    if not query:
        return True
    haystack = " ".join(
        str(record.get(key, ""))
        for key in ("title", "decision", "reason", "follow_up", "topic", "keywords", "source")
    ).lower()
    return query.lower() in haystack


def main() -> int:
    parser = argparse.ArgumentParser(description="Query Guanwei Brain decision index.")
    parser.add_argument("query", nargs="?", default="", help="keyword to search")
    parser.add_argument("--topic", help="topic slug, e.g. hr-aurora")
    parser.add_argument("--date", help="YYYY-MM-DD")
    parser.add_argument("--status", help="active, done, reference")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    records = [
        r for r in load_records()
        if match(r, args.query, args.topic, args.date, args.status)
    ]
    records.sort(key=lambda r: (r.get("date", ""), r.get("id", "")), reverse=True)

    for record in records[: args.limit]:
        print(f"- [{record.get('date')}] {record.get('title')} ({record.get('topic')}, {record.get('status')})")
        if record.get("decision"):
            print(f"  決策/脈絡：{record['decision']}")
        if record.get("follow_up"):
            print(f"  下一步：{record['follow_up']}")
        print(f"  來源：{record.get('source')}")
    if not records:
        print("No matching records.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

