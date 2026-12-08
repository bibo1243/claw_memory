#!/usr/bin/env python3
"""Delete a business card (+ optional Storage image + company registry cleanup)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import bootstrap_env, bucket_name, dump_json, firestore_client, storage_client  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True, help="Card document id")
    parser.add_argument("--keep-image", action="store_true", help="Do not delete Storage image")
    args = parser.parse_args()
    bootstrap_env()

    db = firestore_client()
    ref = db.collection("business_cards").document(args.id)
    snap = ref.get()
    if not snap.exists:
        dump_json({"ok": False, "error": "not_found", "id": args.id})
        return 1

    data = snap.to_dict() or {}
    image_path = data.get("imagePath")
    group_id = data.get("companyGroupId")

    if image_path and not args.keep_image:
        try:
            storage_client().bucket(bucket_name()).blob(image_path).delete()
        except Exception as exc:  # noqa: BLE001
            # Continue deleting Firestore doc even if image missing
            image_error = str(exc)
        else:
            image_error = None
    else:
        image_error = None

    ref.delete()

    company_updated = False
    if group_id:
        company_ref = db.collection("business_card_companies").document(group_id)
        company_snap = company_ref.get()
        if company_snap.exists:
            company = company_snap.to_dict() or {}
            card_ids = [cid for cid in (company.get("cardIds") or []) if cid != args.id]
            if not card_ids:
                company_ref.delete()
            else:
                company_ref.set(
                    {
                        "cardIds": card_ids,
                        "cardCount": len(card_ids),
                        "updatedAt": datetime.now(timezone.utc).isoformat(),
                    },
                    merge=True,
                )
            company_updated = True

    dump_json(
        {
            "ok": True,
            "id": args.id,
            "deletedImage": bool(image_path) and not args.keep_image and not image_error,
            "imageError": image_error,
            "companyUpdated": company_updated,
            "name": data.get("name"),
            "organization": data.get("organization"),
        }
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        dump_json({"ok": False, "error": str(exc)})
        sys.exit(1)
