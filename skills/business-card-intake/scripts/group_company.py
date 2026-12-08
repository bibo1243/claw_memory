#!/usr/bin/env python3
"""Group existing cards under one companyGroupId."""

from __future__ import annotations

import argparse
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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--organization", help="Company display name (used to derive key/group)")
    parser.add_argument("--organization-key", default="")
    parser.add_argument("--company-group-id", default="")
    parser.add_argument("--card-ids", nargs="+", required=True, help="Card ids to group together")
    args = parser.parse_args()
    bootstrap_env()

    key = args.organization_key or normalize_organization_key(args.organization or "")
    group_id = args.company_group_id or company_group_id_for_key(key)
    if not group_id:
        dump_json({"ok": False, "error": "missing company group id / organization"})
        return 1

    db = firestore_client()
    now = datetime.now(timezone.utc).isoformat()
    updated = []
    for card_id in args.card_ids:
        ref = db.collection("business_cards").document(card_id)
        snap = ref.get()
        if not snap.exists:
            continue
        data = snap.to_dict() or {}
        payload = {
            "companyGroupId": group_id,
            "organizationKey": key or data.get("organizationKey") or normalize_organization_key(
                data.get("organization")
            ),
            "updatedAt": now,
        }
        if args.organization and not data.get("organization"):
            payload["organization"] = args.organization
        ref.set(payload, merge=True)
        updated.append(card_id)

    # Upsert company registry doc
    db.collection("business_card_companies").document(group_id).set(
        {
            "id": group_id,
            "organizationKey": key,
            "displayName": args.organization
            or (updated and (db.collection("business_cards").document(updated[0]).get().to_dict() or {}).get("organization"))
            or key,
            "cardIds": updated,
            "cardCount": len(updated),
            "updatedAt": now,
        },
        merge=True,
    )

    dump_json(
        {
            "ok": True,
            "companyGroupId": group_id,
            "organizationKey": key,
            "updatedCardIds": updated,
            "count": len(updated),
        }
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        dump_json({"ok": False, "error": str(exc)})
        sys.exit(1)
