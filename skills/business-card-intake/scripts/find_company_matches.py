#!/usr/bin/env python3
"""Find existing cards that match a company name (same-company grouping)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    bootstrap_env,
    company_group_id_for_key,
    dump_json,
    firestore_client,
    normalize_organization_key,
)


def card_summary(doc_id: str, data: dict) -> dict:
    return {
        "id": doc_id,
        "name": data.get("name"),
        "title": data.get("title"),
        "organization": data.get("organization"),
        "organizationKey": data.get("organizationKey"),
        "companyGroupId": data.get("companyGroupId"),
        "category": data.get("category"),
        "resourceType": data.get("resourceType"),
    }


def find_matches(organization: str, organization_key: str = "", exclude_id: str = "") -> dict:
    key = organization_key or normalize_organization_key(organization)
    group_id = company_group_id_for_key(key) if key else ""
    db = firestore_client()
    matches = []
    seen = set()

    # Prefer indexed field if present
    if key:
        for snap in db.collection("business_cards").where("organizationKey", "==", key).stream():
            if exclude_id and snap.id == exclude_id:
                continue
            seen.add(snap.id)
            matches.append(card_summary(snap.id, snap.to_dict() or {}))

    # Also match by existing companyGroupId
    if group_id:
        for snap in db.collection("business_cards").where("companyGroupId", "==", group_id).stream():
            if snap.id in seen or (exclude_id and snap.id == exclude_id):
                continue
            seen.add(snap.id)
            matches.append(card_summary(snap.id, snap.to_dict() or {}))

    # Fallback scan for older cards without organizationKey
    if key and len(matches) < 20:
        for snap in db.collection("business_cards").stream():
            if snap.id in seen or (exclude_id and snap.id == exclude_id):
                continue
            data = snap.to_dict() or {}
            existing_key = data.get("organizationKey") or normalize_organization_key(
                data.get("organization")
            )
            if existing_key and existing_key == key:
                seen.add(snap.id)
                matches.append(card_summary(snap.id, data))

    # Collect existing group ids from matches
    existing_group_ids = sorted(
        {
            m.get("companyGroupId")
            for m in matches
            if m.get("companyGroupId")
        }
    )

    return {
        "ok": True,
        "organization": organization,
        "organizationKey": key,
        "suggestedCompanyGroupId": existing_group_ids[0] if existing_group_ids else group_id,
        "matchCount": len(matches),
        "matches": matches,
        "shouldAskToGroup": bool(key) and len(matches) > 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--organization", required=True, help="Company / unit name from OCR")
    parser.add_argument("--organization-key", default="", help="Optional precomputed key")
    parser.add_argument("--exclude-id", default="", help="Ignore this card id")
    args = parser.parse_args()
    bootstrap_env()
    dump_json(
        find_matches(
            organization=args.organization,
            organization_key=args.organization_key,
            exclude_id=args.exclude_id,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
