#!/usr/bin/env python3.14
"""Mirror every live file of a Firebase Hosting site into a local deploy dir.

Usage:
  python3.14 mirror_site.py <site> [out_dir]

Steps it performs:
  1. List site versions via Hosting REST API (hex version ids, NOT release ids).
  2. Pick the newest FINALIZED version, download its full file list.
  3. Download every non-reserved file (/__/* skipped) with URL-quoted paths.
  4. Re-download a random sample and byte-compare to prove CDN stability.
Exit codes: 0 = ok, 2 = no finalized version found, 1 = any download/verify failure.

Requires: gcloud CLI authenticated for the project.
Env: CLOUDSDK_PYTHON should point at python3.14+ on this Mac.
"""
import hashlib
import json
import os
import random
import subprocess
import sys
import urllib.parse
import urllib.request

PROJECT = "repair-website-20251213-v2"
API = "https://firebasehosting.googleapis.com/v1beta1"
UA = {"User-Agent": "mirror-patch/1.0"}


def token() -> str:
    return subprocess.check_output(
        ["gcloud", "auth", "print-access-token"], text=True
    ).strip()


def api_json(url: str, tok: str) -> dict:
    req = urllib.request.Request(
        url, headers={"Authorization": f"Bearer {tok}", "X-Goog-User-Project": PROJECT, **UA}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_bytes(path: str) -> bytes:
    url = f"https://{PROJECT//1}.web.app"  # replaced by caller-supplied base
    raise NotImplementedError


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    site = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else f"/tmp/{site}_mirror"
    base = f"https://{site}.web.app"
    tok = token()
    auth = {"Authorization": f"Bearer {tok}", "X-Goog-User-Project": PROJECT}

    # 1. versions list → newest FINALIZED
    data = api_json(f"{API}/sites/{site}/versions?pageSize=10", tok)
    versions = [v for v in data.get("versions", []) if v.get("status") == "FINALIZED"]
    if not versions:
        print(f"NO FINALIZED version on site '{site}'")
        return 2
    ver_id = versions[0]["name"].rstrip("/").split("/")[-1]
    print(f"source version: {ver_id}")

    # 2. file list
    files = api_json(
        f"{API}/sites/{site}/versions/{ver_id}/files?pageSize=100000", tok
    ).get("files", [])
    dl = [f["path"] for f in files if not f["path"].startswith("/__/")]
    print(f"total={len(files)} downloading={len(dl)}")

    # 3. download all
    ok = fail = 0
    failed = []
    for p in dl:
        try:
            req = urllib.request.Request(base + urllib.parse.quote(p), headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
        except Exception as e:  # noqa: BLE001
            failed.append((p, str(e)[:80]))
            fail += 1
            continue
        dest = os.path.join(out_dir, p.lstrip("/"))
        os.makedirs(os.path.dirname(dest) or out_dir, exist_ok=True)
        with open(dest, "wb") as fh:
            fh.write(raw)
        ok += 1
    manifest = os.path.join(out_dir, "_mirror_manifest.json")
    os.makedirs(out_dir, exist_ok=True)
    json.dump(dl, open(manifest, "w"))
    print(f"downloaded ok={ok} fail={fail} manifest={manifest}")
    for p, e in failed[:15]:
        print("FAIL:", p, "|", e)

    # 4. stability sample
    random.seed(42)
    mismatch = 0
    for p in random.sample(dl, min(12, len(dl))):
        req = urllib.request.Request(base + urllib.parse.quote(p), headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            live = r.read()
        local = open(os.path.join(out_dir, p.lstrip("/")), "rb").read()
        if hashlib.sha256(live).digest() != hashlib.sha256(local).digest():
            mismatch += 1
            print("MISMATCH:", p)
    print(f"verify sample mismatch={mismatch} → {'STABLE ✅' if mismatch == 0 else 'UNSTABLE ⚠️'}")
    return 0 if (fail == 0 and mismatch == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
