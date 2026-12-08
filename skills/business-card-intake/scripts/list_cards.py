#!/usr/bin/env python3
"""List recent business cards or fetch one by id."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from google.cloud.firestore import Query  # noqa: E402

from common import bootstrap_env, dump_json, firestore_client  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", help="Fetch one card by id")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    bootstrap_env()
    db = firestore_client()
    if args.id:
        snap = db.collection("business_cards").document(args.id).get()
        if not snap.exists:
            dump_json({"ok": False, "error": "not_found", "id": args.id})
            return 1
        dump_json({"ok": True, "card": snap.to_dict()})
        return 0

    docs = (
        db.collection("business_cards")
        .order_by("updatedAt", direction=Query.DESCENDING)
        .limit(args.limit)
        .stream()
    )
    cards = [doc.to_dict() for doc in docs]
    dump_json({"ok": True, "count": len(cards), "cards": cards})
    return 0


if __name__ == "__main__":
    sys.exit(main())
