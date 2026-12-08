#!/usr/bin/env python3
"""Update fields on an existing business card (JSON merge)."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    bootstrap_env,
    company_group_id_for_key,
    dump_json,
    firestore_client,
    normalize_organization_key,
)
from find_company_matches import find_matches  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True)
    parser.add_argument("--json", required=True, help="JSON object of fields to merge")
    parser.add_argument("--regroup", action="store_true", help="Recompute company group from organization")
    args = parser.parse_args()
    bootstrap_env()

    patch = json.loads(Path(args.json).read_text(encoding="utf-8"))
    if not isinstance(patch, dict):
        raise ValueError("patch JSON must be an object")

    db = firestore_client()
    ref = db.collection("business_cards").document(args.id)
    snap = ref.get()
    if not snap.exists:
        dump_json({"ok": False, "error": "not_found", "id": args.id})
        return 1

    existing = snap.to_dict() or {}
    merged = {**existing, **patch, "id": args.id}
    merged["updatedAt"] = datetime.now(timezone.utc).isoformat()

    if "organization" in patch or args.regroup:
        org_key = normalize_organization_key(merged.get("organization"))
        merged["organizationKey"] = org_key
        if org_key:
            match = find_matches(merged.get("organization") or "", organization_key=org_key, exclude_id=args.id)
            merged["companyGroupId"] = (
                patch.get("companyGroupId")
                or match.get("suggestedCompanyGroupId")
                or company_group_id_for_key(org_key)
            )
        elif "companyGroupId" not in patch:
            merged["companyGroupId"] = ""

    ref.set(merged, merge=True)

    group_id = merged.get("companyGroupId")
    if group_id:
        company_ref = db.collection("business_card_companies").document(group_id)
        company_snap = company_ref.get()
        company = company_snap.to_dict() if company_snap.exists else {}
        card_ids = list(company.get("cardIds") or [])
        if args.id not in card_ids:
            card_ids.append(args.id)
        company_ref.set(
            {
                "id": group_id,
                "organizationKey": merged.get("organizationKey") or company.get("organizationKey") or "",
                "displayName": merged.get("organization")
                or company.get("displayName")
                or merged.get("organizationKey")
                or group_id,
                "cardIds": card_ids,
                "cardCount": len(card_ids),
                "updatedAt": merged["updatedAt"],
            },
            merge=True,
        )

    dump_json({"ok": True, "id": args.id, "card": merged})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        dump_json({"ok": False, "error": str(exc)})
        sys.exit(1)
