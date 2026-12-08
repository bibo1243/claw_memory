#!/usr/bin/env python3
"""
Validate a formal work-log DOCX before delivery.

Checks:
1. DOCX exists and contains HTTP(S) hyperlinks.
2. No local/file links are embedded.
3. Hyperlinks can be opened anonymously (best-effort, no cookies).
4. Google / Microsoft cloud links do not redirect to login or access-request pages.

Exit codes:
0 = all checks passed
1 = one or more checks failed
2 = usage / file errors
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, build_opener
import xml.etree.ElementTree as ET


REL_NS = {"rel": "http://schemas.openxmlformats.org/package/2006/relationships"}
HTTP_TIMEOUT = 20
MAX_READ = 65536
USER_AGENT = "Mozilla/5.0 (compatible; WorkLogValidator/1.0)"

GOOGLE_DENY_PATTERNS = [
    "you need access",
    "request access",
    "需要存取權",
    "要求存取權",
    "請求存取權",
]

MICROSOFT_DENY_PATTERNS = [
    "sign in to your account",
    "need permission",
    "you need permission",
    "需要權限",
    "登入您的帳戶",
]


@dataclass
class LinkCheck:
    url: str
    platform: str
    final_url: str | None
    ok: bool
    status: str
    note: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate work-log delivery links inside a DOCX.")
    parser.add_argument("docx_path", help="Absolute path to the formal work-log DOCX.")
    parser.add_argument("--json", action="store_true", help="Output JSON report.")
    parser.add_argument("--skip-network", action="store_true", help="Skip anonymous URL accessibility checks.")
    return parser.parse_args()


def extract_hyperlinks(docx_path: Path) -> list[str]:
    if not docx_path.exists():
        raise FileNotFoundError(f"找不到 DOCX：{docx_path}")
    if docx_path.suffix.lower() != ".docx":
        raise ValueError(f"不是 DOCX 檔：{docx_path}")

    with zipfile.ZipFile(docx_path) as zf:
        rel_names = [name for name in zf.namelist() if name.endswith(".rels")]
        urls: list[str] = []
        for rel_name in rel_names:
            if not rel_name.startswith("word/"):
                continue
            root = ET.fromstring(zf.read(rel_name))
            for rel in root.findall("rel:Relationship", REL_NS):
                if rel.attrib.get("Type", "").endswith("/hyperlink"):
                    target = rel.attrib.get("Target", "").strip()
                    if target:
                        urls.append(target)
        return urls


def detect_platform(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if "docs.google.com" in host or "drive.google.com" in host:
        return "google"
    if "sharepoint.com" in host or "onedrive.live.com" in host or "1drv.ms" in host:
        return "microsoft"
    return "generic"


def is_local_or_invalid(url: str) -> tuple[bool, str]:
    lowered = url.lower()
    if lowered.startswith("file://"):
        return True, "內嵌了 file:// 本機連結"
    if lowered.startswith("/users/") or lowered.startswith("/"):
        return True, "內嵌了本機路徑"
    if not lowered.startswith("http://") and not lowered.startswith("https://"):
        return True, "不是 HTTP(S) 連結"
    return False, ""


def fetch_anonymous(url: str) -> tuple[str | None, str, str]:
    opener = build_opener()
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with opener.open(req, timeout=HTTP_TIMEOUT) as resp:
        final_url = resp.geturl()
        content_type = resp.headers.get("Content-Type", "")
        raw = resp.read(MAX_READ)
    try:
        body = raw.decode("utf-8", "replace")
    except Exception:
        body = raw.decode("latin-1", "replace")
    return final_url, content_type, html.unescape(body)


def body_contains_any(body: str, patterns: Iterable[str]) -> str | None:
    lowered = body.lower()
    for pat in patterns:
        if pat.lower() in lowered:
            return pat
    return None


def check_url(url: str, skip_network: bool) -> LinkCheck:
    platform = detect_platform(url)
    local, note = is_local_or_invalid(url)
    if local:
        return LinkCheck(url=url, platform=platform, final_url=None, ok=False, status="FAIL", note=note)

    if skip_network:
        return LinkCheck(url=url, platform=platform, final_url=None, ok=True, status="SKIP", note="已略過網路檢查")

    try:
        final_url, content_type, body = fetch_anonymous(url)
    except HTTPError as exc:
        return LinkCheck(
            url=url,
            platform=platform,
            final_url=getattr(exc, "url", None),
            ok=False,
            status="FAIL",
            note=f"匿名存取 HTTP {exc.code}",
        )
    except URLError as exc:
        return LinkCheck(
            url=url,
            platform=platform,
            final_url=None,
            ok=False,
            status="FAIL",
            note=f"匿名存取失敗：{exc.reason}",
        )
    except Exception as exc:
        return LinkCheck(
            url=url,
            platform=platform,
            final_url=None,
            ok=False,
            status="FAIL",
            note=f"匿名存取例外：{exc}",
        )

    final_lower = (final_url or "").lower()
    body_lower = body.lower()

    if "accounts.google.com" in final_lower or "servicelogin" in final_lower:
        return LinkCheck(url=url, platform=platform, final_url=final_url, ok=False, status="FAIL", note="Google 連結導向登入頁")
    if "login.microsoftonline.com" in final_lower or "login.live.com" in final_lower:
        return LinkCheck(url=url, platform=platform, final_url=final_url, ok=False, status="FAIL", note="Microsoft 連結導向登入頁")

    if platform == "google":
        hit = body_contains_any(body_lower, GOOGLE_DENY_PATTERNS)
        if hit:
            return LinkCheck(url=url, platform=platform, final_url=final_url, ok=False, status="FAIL", note=f"Google 頁面顯示受限：{hit}")
    elif platform == "microsoft":
        hit = body_contains_any(body_lower, MICROSOFT_DENY_PATTERNS)
        if hit:
            return LinkCheck(url=url, platform=platform, final_url=final_url, ok=False, status="FAIL", note=f"Microsoft 頁面顯示受限：{hit}")

    if re.search(r"access denied|forbidden", body_lower):
        return LinkCheck(url=url, platform=platform, final_url=final_url, ok=False, status="FAIL", note="頁面顯示存取被拒")

    return LinkCheck(url=url, platform=platform, final_url=final_url, ok=True, status="PASS", note="匿名可開啟")


def main() -> int:
    args = parse_args()
    docx_path = Path(args.docx_path).expanduser().resolve()
    try:
        urls = extract_hyperlinks(docx_path)
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 2

    unique_urls: list[str] = []
    seen = set()
    for url in urls:
        if url not in seen:
            seen.add(url)
            unique_urls.append(url)

    checks = [check_url(url, args.skip_network) for url in unique_urls]
    summary = {
        "docx_path": str(docx_path),
        "hyperlink_count": len(unique_urls),
        "pass_count": sum(1 for c in checks if c.ok),
        "fail_count": sum(1 for c in checks if not c.ok),
        "checks": [asdict(c) for c in checks],
    }

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"DOCX: {docx_path}")
        print(f"超連結數量: {len(unique_urls)}")
        for item in checks:
            marker = "✅" if item.ok else "❌"
            print(f"{marker} [{item.status}] {item.note}")
            print(f"    URL: {item.url}")
            if item.final_url:
                print(f"    Final: {item.final_url}")

    return 0 if summary["fail_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
