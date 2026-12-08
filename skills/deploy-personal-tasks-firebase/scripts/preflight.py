#!/usr/bin/env python3
"""Read-only deployment preflight for the personal task Firebase Hosting site."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


EXPECTED_SITE = "tkcy-personal-tasks"
EXPECTED_PUBLIC = "personal-tasks-deploy"
CONFIG_REL = Path("repair-website/firebase.personal-tasks.json")
SOURCE_REL = Path("repair-website/public/personal-tasks")
PACKAGE_REL = Path("repair-website/personal-tasks-deploy/personal-tasks")
SOURCE_SHARED_REL = Path("repair-website/public/shared/performance-membership.js")
PACKAGE_SHARED_REL = Path("repair-website/personal-tasks-deploy/shared/performance-membership.js")
CORE_FILES = ("index.html", "app.js", "styles.css")


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def files_under(root: Path) -> dict[Path, Path]:
    return {
        path.relative_to(root): path
        for path in root.rglob("*")
        if path.is_file() and path.name != ".DS_Store"
    }


def workspace_root(raw: str) -> Path:
    candidate = Path(raw).expanduser().resolve()
    if candidate.name == "repair-website":
        candidate = candidate.parent
    if not (candidate / "repair-website").is_dir():
        raise ValueError(f"找不到 repair-website：{candidate}")
    return candidate


def hosting_entry(config: dict) -> dict:
    hosting = config.get("hosting", [])
    entries = hosting if isinstance(hosting, list) else [hosting]
    matches = [entry for entry in entries if entry.get("site") == EXPECTED_SITE]
    if len(matches) != 1:
        raise ValueError(f"設定必須且只能包含一個 site={EXPECTED_SITE}")
    return matches[0]


def has_no_store_header(entry: dict) -> bool:
    for rule in entry.get("headers", []):
        if rule.get("source") != "/personal-tasks/**":
            continue
        for header in rule.get("headers", []):
            if header.get("key", "").lower() == "cache-control" and "no-store" in header.get("value", "").lower():
                return True
    return False


def version_errors(source: Path) -> list[str]:
    app_text = (source / "app.js").read_text(encoding="utf-8")
    index_text = (source / "index.html").read_text(encoding="utf-8")
    app_match = re.search(r'const APP_VERSION\s*=\s*"([^"]+)"', app_text)
    preview_match = re.search(r'currentPreviewVersion\s*=\s*"([^"]+)"', index_text)
    errors: list[str] = []
    if not app_match or not preview_match:
        return ["無法讀取 APP_VERSION 或 currentPreviewVersion"]
    app_version = app_match.group(1)
    preview_version = preview_match.group(1)
    if app_version != preview_version:
        errors.append(f"APP_VERSION={app_version} 與 currentPreviewVersion={preview_version} 不一致")
    local_assets = re.findall(r'(?:src|href)="\./(?:app\.js|styles\.css|display-mode\.js|manifest\.webmanifest)\?v=([^"]+)"', index_text)
    mismatches = sorted({value for value in local_assets if value != app_version})
    if mismatches:
        errors.append(f"本地核心資產版本與 APP_VERSION 不一致：{', '.join(mismatches)}")
    return errors


def public_file_warnings(package_root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    archives: list[Path] = []
    tests: list[Path] = []
    for path in package_root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(package_root)
        lowered = path.name.lower()
        if lowered == ".env" or lowered.endswith((".pem", ".key", ".p12")) or "service-account" in lowered or "firebase-adminsdk" in lowered:
            errors.append(f"疑似機密檔案：{rel}")
        elif lowered.endswith((".tar.gz", ".zip")) or ".before-" in lowered:
            archives.append(rel)
        elif lowered.endswith((".test.mjs", ".browser.test.mjs")):
            tests.append(rel)
    if tests:
        warnings.append(f"公開包含 {len(tests)} 個測試檔；請確認是否仍要保留在 Hosting 套件")
    for rel in sorted(archives):
        warnings.append(f"公開包含備份/封存檔：{rel}")
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="個人app 工作區或 repair-website 路徑")
    args = parser.parse_args()

    try:
        root = workspace_root(args.repo)
    except ValueError as error:
        print(f"ERROR {error}")
        return 2

    config_path = root / CONFIG_REL
    source = root / SOURCE_REL
    package = root / PACKAGE_REL
    required = [config_path, source, package, root / SOURCE_SHARED_REL, root / PACKAGE_SHARED_REL]
    missing_required = [str(path) for path in required if not path.exists()]
    if missing_required:
        for path in missing_required:
            print(f"ERROR 缺少必要路徑：{path}")
        return 2

    errors: list[str] = []
    warnings: list[str] = []
    try:
        entry = hosting_entry(json.loads(config_path.read_text(encoding="utf-8")))
    except (ValueError, json.JSONDecodeError) as error:
        print(f"ERROR Firebase 設定錯誤：{error}")
        return 2

    if entry.get("public") != EXPECTED_PUBLIC:
        errors.append(f"public={entry.get('public')!r}，預期 {EXPECTED_PUBLIC!r}")
    if not has_no_store_header(entry):
        warnings.append("/personal-tasks/** 未找到含 no-store 的 Cache-Control 規則")

    source_files = files_under(source)
    package_files = files_under(package)
    missing = sorted(source_files.keys() - package_files.keys())
    extra = sorted(package_files.keys() - source_files.keys())
    changed = sorted(
        rel for rel in source_files.keys() & package_files.keys()
        if digest(source_files[rel]) != digest(package_files[rel])
    )
    for rel in missing:
        errors.append(f"部署包缺檔：{rel}")
    for rel in extra:
        errors.append(f"部署包多出檔案：{rel}")
    for rel in changed:
        errors.append(f"來源與部署包不同：{rel}")

    source_shared = root / SOURCE_SHARED_REL
    package_shared = root / PACKAGE_SHARED_REL
    if digest(source_shared) != digest(package_shared):
        errors.append("shared/performance-membership.js 來源與部署包不同")

    errors.extend(version_errors(source))
    secret_errors, public_warnings = public_file_warnings(root / Path("repair-website/personal-tasks-deploy"))
    errors.extend(secret_errors)
    warnings.extend(public_warnings)

    print(f"OK Firebase site={EXPECTED_SITE} public={EXPECTED_PUBLIC}")
    print(f"OK 來源檔案={len(source_files)} 部署包檔案={len(package_files)}")
    for name in CORE_FILES:
        print(f"HASH {name} {digest(source / name)}")
    for warning in warnings:
        print(f"WARN {warning}")
    for error in errors:
        print(f"ERROR {error}")

    if errors:
        print("BLOCKED 修正以上錯誤後才可部署")
        return 1
    print("READY 個人任務 Firebase 獨立部署預檢通過")
    return 0


if __name__ == "__main__":
    sys.exit(main())
