#!/usr/bin/env python3
"""Shared Firebase helpers for business-card intake."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path

from google.cloud import firestore, storage
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials

HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
DEFAULT_PROJECT = "repair-website-20251213-v2"
DEFAULT_BUCKET = "repair-website-20251213-v2.firebasestorage.app"

DEFAULT_CATEGORIES = [
    "贊助商／企業",
    "政府／公部門",
    "社福／NPO 同業",
    "醫療／專業人士",
    "志工／個人",
    "媒體／公關",
    "其他",
]

# Common corporate suffixes stripped for matching (order matters: longer first)
_ORG_SUFFIXES = (
    "股份有限公司",
    "有限責任公司",
    "有限公司",
    "財團法人",
    "社團法人",
    "基金會",
    "協會",
    "合作社",
    "事務所",
    "工作室",
    "醫院",
    "co.,ltd.",
    "co., ltd.",
    "co ltd",
    "ltd.",
    "ltd",
    "inc.",
    "inc",
    "llc",
    "corp.",
    "corp",
)


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        os.environ.setdefault(key, value)


def bootstrap_env() -> None:
    load_dotenv(HERMES_HOME / ".env")
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def project_id() -> str:
    return os.environ.get("BUSINESS_CARDS_FIREBASE_PROJECT", DEFAULT_PROJECT)


def bucket_name() -> str:
    return os.environ.get("BUSINESS_CARDS_STORAGE_BUCKET", DEFAULT_BUCKET)


def owner_uid() -> str:
    return os.environ.get("BUSINESS_CARDS_OWNER_UID", "").strip()


def normalize_organization_key(name: str | None) -> str:
    """Normalize company name for same-company matching."""
    text = unicodedata.normalize("NFKC", str(name or "")).strip().lower()
    if not text:
        return ""
    text = text.replace("　", " ")
    text = re.sub(
        r"[\s\-_/\\|.,，。、()（）【】\[\]{}「」『』\"'`~!@#$%^&*+=:;?？]+",
        "",
        text,
    )
    changed = True
    while changed and text:
        changed = False
        for suffix in _ORG_SUFFIXES:
            s = re.sub(r"[\s\-_/\\|.,]+", "", suffix.lower())
            if text.endswith(s) and len(text) > len(s):
                text = text[: -len(s)]
                changed = True
                break
    return text


def company_group_id_for_key(organization_key: str) -> str:
    """Stable group id derived from organizationKey."""
    key = (organization_key or "").strip()
    if not key:
        return ""
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    return f"co_{digest}"


def _credentials():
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


def firestore_client() -> firestore.Client:
    return firestore.Client(project=project_id(), credentials=_credentials())


def storage_client() -> storage.Client:
    return storage.Client(project=project_id(), credentials=_credentials())


def dump_json(data) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
