#!/usr/bin/env python3
"""List business cards grouped by company."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    bootstrap_env,
    dump_json,
    firestore_client,
    normalize_organization_key,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--organization", default="", help="Only this company (display or raw)")
    parser.add_argument("--organization-key", default="")
    args = parser.parse_args()
    bootstrap_env()
    db = firestore_client()

    want_key = args.organization_key or normalize_organization_key(args.organization)

    groups: dict[str, dict] = {}
    for snap in db.collection("business_cards").stream():
        data = snap.to_dict() or {}
        key = data.get("organizationKey") or normalize_organization_key(data.get("organization"))
        if want_key and key != want_key:
            continue
        group_id = data.get("companyGroupId") or (f"ungrouped:{key}" if key else "ungrouped")
        bucket = groups.setdefault(
            group_id,
            {
                "companyGroupId": data.get("companyGroupId") or "",
                "organizationKey": key,
                "displayName": data.get("organization") or "(未填公司)",
                "cards": [],
            },
        )
        if data.get("organization") and bucket["displayName"] in ("(未填公司)", key):
            bucket["displayName"] = data.get("organization")
        bucket["cards"].append(
            {
                "id": snap.id,
                "name": data.get("name"),
                "title": data.get("title"),
                "category": data.get("category"),
                "resourceType": data.get("resourceType"),
            }
        )

    result = sorted(groups.values(), key=lambda g: (-len(g["cards"]), g.get("displayName") or ""))
    for g in result:
        g["count"] = len(g["cards"])

    dump_json({"ok": True, "groupCount": len(result), "groups": result})
    return 0


if __name__ == "__main__":
    sys.exit(main())
