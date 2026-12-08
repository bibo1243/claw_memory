#!/usr/bin/env python3
"""Enqueue confirmed cashflow transactions or AI daily reports."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from google.cloud import firestore
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials

HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
PROJECT_ID = "repair-website-20251213-v2"
DATABASE_ID = "personal-finance-inbox"
EVENT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'").strip('"'))


def credentials():
    sa_path = (
        os.environ.get("BUSINESS_CARDS_SERVICE_ACCOUNT_JSON")
        or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        or ""
    ).strip()
    if sa_path and Path(sa_path).exists():
        return service_account.Credentials.from_service_account_file(sa_path)
    token = subprocess.check_output(
        ["gcloud", "auth", "print-access-token"],
        text=True,
        stderr=subprocess.PIPE,
    ).strip()
    if not token:
        raise RuntimeError("gcloud auth print-access-token returned empty token")
    return Credentials(token=token)


def safe_event_id(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]", "_", value).strip("_")
    if not slug or len(slug) > 80 or not EVENT_ID_RE.match(slug):
        raise ValueError(f"unsafe eventId: {value}")
    return slug


def normalize_event(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("event must be an object")
    event_type = raw.get("type") or raw.get("eventType")
    if event_type not in {"transaction.add", "daily_report.add"}:
        raise ValueError("event.type supports transaction.add or daily_report.add")
    payload_name = "transaction" if event_type == "transaction.add" else "report"
    record = raw.get(payload_name)
    if not isinstance(record, dict):
        raise ValueError(f"event.{payload_name} is required")
    source_key = record.get("sourceKey")
    event_id = raw.get("eventId") or source_key
    if not event_id:
        raise ValueError(f"eventId or {payload_name}.sourceKey is required")
    event_id = safe_event_id(str(event_id))
    if not source_key:
        record = {**record, "sourceKey": event_id}
    return {
        "eventId": event_id,
        "type": event_type,
        payload_name: record,
        "sourceKey": record["sourceKey"],
    }


def events_from_payload(payload: dict) -> list[dict]:
    if payload.get("format") == "cashflow-gatekeeper-events-v1":
        events = payload.get("events")
        if not isinstance(events, list) or not events:
            raise ValueError("events must be a non-empty array")
        if len(events) > 100:
            raise ValueError("events must have at most 100 items")
        return [normalize_event(event) for event in events]
    return [normalize_event(payload)]


def main() -> int:
    load_dotenv(HERMES_HOME / ".env")
    parser = argparse.ArgumentParser(description="Enqueue confirmed finance transactions or AI daily reports")
    parser.add_argument("--bundle", help="JSON object or cashflow-gatekeeper-events-v1 bundle")
    parser.add_argument("--file", help="Path to a JSON file")
    args = parser.parse_args()
    if bool(args.bundle) == bool(args.file):
        raise SystemExit("Provide exactly one of --bundle or --file")
    raw = args.bundle if args.bundle else Path(args.file).read_text(encoding="utf-8")
    payload = json.loads(raw)
    events = events_from_payload(payload)
    client = firestore.Client(project=PROJECT_ID, credentials=credentials(), database=DATABASE_ID)
    written = []
    for event in events:
        ref = client.collection("events").document(event["eventId"])
        existing = ref.get()
        if existing.exists:
            data = existing.to_dict() or {}
            written.append({"eventId": event["eventId"], "status": data.get("status", "exists"), "duplicate": True})
            continue
        document = {
            "format": "cashflow-gatekeeper-events-v1",
            "eventId": event["eventId"],
            "type": event["type"],
            "sourceKey": event["sourceKey"],
            "status": "pending",
            "channel": "telegram" if event["type"] == "transaction.add" else event.get("report", {}).get("source", "agent"),
            "createdAt": datetime.now(timezone.utc),
        }
        payload_name = "transaction" if event["type"] == "transaction.add" else "report"
        document[payload_name] = event[payload_name]
        ref.set(document)
        written.append({"eventId": event["eventId"], "status": "pending", "duplicate": False})
    json.dump({"ok": True, "database": DATABASE_ID, "events": written}, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
