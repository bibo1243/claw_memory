#!/usr/bin/env python3
"""Save a confirmed business card JSON (+ optional image) to Firebase."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    DEFAULT_CATEGORIES,
    bootstrap_env,
    bucket_name,
    company_group_id_for_key,
    dump_json,
    firestore_client,
    normalize_organization_key,
    owner_uid,
    storage_client,
)
from compress_image import compress_image  # noqa: E402
from find_company_matches import find_matches  # noqa: E402


REQUIRED_TOP = ("name", "category")


def load_card(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("card JSON must be an object")
    return data


def normalize(card: dict, *, group_with_company: bool = True) -> dict:
    out = dict(card)
    for key in REQUIRED_TOP:
        if not str(out.get(key, "")).strip():
            raise ValueError(f"missing required field: {key}")

    category = str(out["category"]).strip()
    if category not in DEFAULT_CATEGORIES and category not in set(
        out.get("_allowedCategories") or []
    ):
        out["categoryNote"] = out.get("categoryNote") or "custom_or_extended_category"

    for key in ("phones", "emails", "addresses", "websites", "socials", "tags"):
        val = out.get(key)
        if val is None:
            out[key] = []
        elif isinstance(val, str):
            out[key] = [val] if val.strip() else []
        elif not isinstance(val, list):
            raise ValueError(f"{key} must be a list")

    out["name"] = str(out["name"]).strip()
    if out.get("organization") is not None:
        out["organization"] = str(out.get("organization") or "").strip()

    org_key = str(out.get("organizationKey") or "").strip() or normalize_organization_key(
        out.get("organization")
    )
    out["organizationKey"] = org_key

    # Company grouping
    explicit_group = str(out.get("companyGroupId") or "").strip()
    if not group_with_company:
        out["companyGroupId"] = ""
    elif explicit_group:
        out["companyGroupId"] = explicit_group
    elif org_key:
        # Reuse existing group if matches found, else stable new id
        match = find_matches(out.get("organization") or "", organization_key=org_key)
        out["companyGroupId"] = match.get("suggestedCompanyGroupId") or company_group_id_for_key(
            org_key
        )
        out["_companyMatchCount"] = match.get("matchCount", 0)
    else:
        out["companyGroupId"] = ""

    out["status"] = "saved"
    out["source"] = out.get("source") or "telegram"
    now = datetime.now(timezone.utc).isoformat()
    out["createdAt"] = out.get("createdAt") or now
    out["updatedAt"] = now
    uid = owner_uid()
    if uid:
        out["ownerUid"] = uid
        out["createdByUid"] = out.get("createdByUid") or uid
    out.setdefault("createdBy", "hermes-telegram")
    return out


def upload_image(card_id: str, image_path: Path) -> dict:
    tmp = Path("/tmp") / f"business-card-{card_id}.jpg"
    compressed = compress_image(image_path, tmp, max_bytes=100 * 1024)
    if not compressed.get("ok"):
        raise RuntimeError(compressed.get("error") or "compress failed")

    client = storage_client()
    blob_path = f"business_cards/{card_id}/card.jpg"
    blob = client.bucket(bucket_name()).blob(blob_path)
    blob.upload_from_filename(str(tmp), content_type="image/jpeg")
    return {
        "imagePath": blob_path,
        "imageBytes": compressed["bytes"],
        "imageContentType": "image/jpeg",
        "imageBucket": bucket_name(),
        "imageUrl": f"gs://{bucket_name()}/{blob_path}",
    }


def upsert_company_registry(db, card: dict) -> None:
    group_id = card.get("companyGroupId")
    if not group_id:
        return
    ref = db.collection("business_card_companies").document(group_id)
    snap = ref.get()
    existing = snap.to_dict() if snap.exists else {}
    card_ids = list(existing.get("cardIds") or [])
    if card["id"] not in card_ids:
        card_ids.append(card["id"])
    ref.set(
        {
            "id": group_id,
            "organizationKey": card.get("organizationKey") or existing.get("organizationKey") or "",
            "displayName": card.get("organization")
            or existing.get("displayName")
            or card.get("organizationKey")
            or group_id,
            "cardIds": card_ids,
            "cardCount": len(card_ids),
            "updatedAt": card.get("updatedAt"),
        },
        merge=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True, help="Path to confirmed card JSON")
    parser.add_argument("--image", help="Optional original card image path")
    parser.add_argument("--card-id", help="Optional document id")
    parser.add_argument(
        "--group-with-company",
        dest="group_with_company",
        action="store_true",
        default=True,
        help="Attach to same-company group (default)",
    )
    parser.add_argument(
        "--no-group-with-company",
        dest="group_with_company",
        action="store_false",
        help="Do not attach companyGroupId",
    )
    parser.add_argument(
        "--company-group-id",
        default="",
        help="Force a companyGroupId (overrides auto match)",
    )
    args = parser.parse_args()

    bootstrap_env()
    raw = load_card(Path(args.json))
    if args.company_group_id:
        raw["companyGroupId"] = args.company_group_id
    card = normalize(raw, group_with_company=args.group_with_company)
    card_id = args.card_id or card.get("id") or uuid.uuid4().hex
    card["id"] = card_id

    if args.image:
        card.update(upload_image(card_id, Path(args.image)))

    match_count = card.pop("_companyMatchCount", None)
    card.pop("_allowedCategories", None)

    db = firestore_client()
    db.collection("business_cards").document(card_id).set(card, merge=True)
    upsert_company_registry(db, card)
    dump_json(
        {
            "ok": True,
            "id": card_id,
            "companyGroupId": card.get("companyGroupId") or "",
            "organizationKey": card.get("organizationKey") or "",
            "companyMatchCount": match_count,
            "card": card,
        }
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        dump_json({"ok": False, "error": str(exc)})
        sys.exit(1)
