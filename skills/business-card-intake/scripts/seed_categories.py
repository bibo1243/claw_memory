#!/usr/bin/env python3
"""Seed / update business_card_settings/categories."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    DEFAULT_CATEGORIES,
    bootstrap_env,
    dump_json,
    firestore_client,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--categories",
        nargs="*",
        default=None,
        help="Optional category list; defaults to the fixed NPO set",
    )
    args = parser.parse_args()
    bootstrap_env()
    categories = args.categories or DEFAULT_CATEGORIES
    db = firestore_client()
    payload = {
        "categories": categories,
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "source": "hermes-business-card-intake",
    }
    db.collection("business_card_settings").document("categories").set(payload, merge=True)
    dump_json({"ok": True, "path": "business_card_settings/categories", **payload})
    return 0


if __name__ == "__main__":
    sys.exit(main())
