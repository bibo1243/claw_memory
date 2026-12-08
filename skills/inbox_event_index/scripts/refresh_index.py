#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote


SKILL_DIR = Path(__file__).resolve().parents[1]
REFERENCE_DIR = SKILL_DIR / "references"
INBOX_ROOT = Path("/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/Inbox")

DATE_PATTERNS = [
    re.compile(r"(20\d{2})[.\-/年](\d{1,2})[.\-/月](\d{1,2})"),
    re.compile(r"(11\d)[.\-/年](\d{1,2})[.\-/月](\d{1,2})"),
    re.compile(r"(?<!\d)(\d{8})(?!\d)"),
    re.compile(r"(?<!\d)(\d{7})(?!\d)"),
    re.compile(r"(?<!\d)(\d{6})(?!\d)"),
]

TAG_RULES = {
    "人資/震旦": ["人資", "震旦", "aurora", "打卡", "出勤", "考勤", "班表", "薪", "特休", "請假", "排班"],
    "會議記錄": ["會議", "紀錄", "議程", "逐字", "主管會議", "組織發展", "組織督導", "會務"],
    "董事會": ["董事會", "提案", "決算", "蓮友", "慈益"],
    "財務/捐贈": ["財務", "決算", "總分類帳", "捐贈", "受贈", "物資", "基金", "報表", "零用金"],
    "法規/辦法": ["辦法", "工作規則", "契約", "法令", "勞檢", "宿舍", "停車", "性騷擾"],
    "社資/姿斐": ["姿斐", "社資", "社會資源", "研發"],
    "兒少/家園": ["兒家", "少家", "慈馨", "兒少", "家園", "社工", "心輔", "保育"],
    "信件匯出": ["信件", "email.txt", "fwd", "請審閱", "請核示"],
    "影音/逐字": ["mp3", "m4a", "aac", "mp4", "whisper", "transcript", "逐字"],
    "閱讀/學習": ["只管去做", "小強升職記", "讀書", "epub", "pdf"],
    "程式/自動化": [".py", "payload", ".json", ".csv", "parse", "update_docx"],
}


def decode(value: str) -> str:
    try:
        return unquote(value)
    except Exception:
        return value


def normalize_date(text: str) -> str | None:
    decoded = decode(text)
    for pattern in DATE_PATTERNS:
        match = pattern.search(decoded)
        if not match:
            continue
        if len(match.groups()) == 3:
            year = int(match.group(1))
            month = int(match.group(2))
            day = int(match.group(3))
            if 110 <= year <= 199:
                year += 1911
        else:
            raw = match.group(1)
            if len(raw) == 8:
                year = int(raw[:4])
                month = int(raw[4:6])
                day = int(raw[6:8])
            elif len(raw) == 7:
                year = int(raw[:3]) + 1911
                month = int(raw[3:5])
                day = int(raw[5:7])
            else:
                year = int(raw[:2]) + 2000
                month = int(raw[2:4])
                day = int(raw[4:6])
        try:
            return datetime(year, month, day).date().isoformat()
        except ValueError:
            continue
    return None


def tags_for(text: str) -> list[str]:
    haystack = decode(text).lower()
    tags = []
    for tag, needles in TAG_RULES.items():
        if any(needle.lower() in haystack for needle in needles):
            tags.append(tag)
    return sorted(set(tags))


def event_key_for(relative: Path) -> str:
    parts = [decode(part) for part in relative.parts]
    if not parts:
        return "Inbox"
    if len(parts) >= 2 and parts[0] in {"白梅芳_信件", "%E7%99%BD%E6%A2%85%E8%8A%B3_%E4%BF%A1%E4%BB%B6"}:
        return "/".join(parts[:2])
    if len(parts) >= 2 and parts[0] in {"0past週", "0暫存區", "0行政資料", "inbox"}:
        return "/".join(parts[:2])
    if len(parts) == 1:
        return "Inbox loose files"
    return parts[0]


def event_title(event_key: str) -> str:
    return decode(event_key).replace("%2F", "/")


def file_record(path: Path) -> dict:
    stat = path.stat()
    relative = path.relative_to(INBOX_ROOT)
    decoded_relative = Path(*[decode(part) for part in relative.parts])
    text = str(decoded_relative)
    return {
        "path": str(path),
        "relative_path": str(relative),
        "decoded_relative_path": text,
        "name": path.name,
        "decoded_name": decode(path.name),
        "extension": path.suffix.lower().lstrip(".") or "(none)",
        "size_bytes": stat.st_size,
        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
        "date_hint": normalize_date(text),
        "tags": tags_for(text),
        "event_key": event_key_for(relative),
    }


def build_index() -> dict:
    files = []
    skipped = []
    for root, dirs, names in os.walk(INBOX_ROOT):
        dirs[:] = [d for d in dirs if d not in {"__pycache__", ".git"}]
        for name in names:
            if name == ".DS_Store" or name.startswith("~$"):
                skipped.append(str(Path(root, name).relative_to(INBOX_ROOT)))
                continue
            path = Path(root, name)
            try:
                files.append(file_record(path))
            except OSError as exc:
                skipped.append(f"{path}: {exc}")

    events: dict[str, dict] = {}
    for record in files:
        key = record["event_key"]
        item = events.setdefault(
            key,
            {
                "event_key": key,
                "title": event_title(key),
                "date_hint": normalize_date(key),
                "tags": [],
                "file_count": 0,
                "total_size_bytes": 0,
                "extensions": {},
                "paths": [],
                "notable_files": [],
            },
        )
        item["file_count"] += 1
        item["total_size_bytes"] += record["size_bytes"]
        item["paths"].append(record["decoded_relative_path"])
        item["tags"].extend(record["tags"])
        if len(item["notable_files"]) < 12:
            item["notable_files"].append(record["decoded_relative_path"])
        item["extensions"][record["extension"]] = item["extensions"].get(record["extension"], 0) + 1
        if not item["date_hint"] and record["date_hint"]:
            item["date_hint"] = record["date_hint"]

    for item in events.values():
        item["tags"] = sorted(set(item["tags"] or tags_for(item["title"])))
        item["extensions"] = dict(sorted(item["extensions"].items(), key=lambda pair: (-pair[1], pair[0])))
        item["paths"] = sorted(item["paths"])

    ext_counts = Counter(record["extension"] for record in files)
    tag_counts = Counter(tag for record in files for tag in record["tags"])
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "inbox_root": str(INBOX_ROOT),
        "stats": {
            "file_count": len(files),
            "event_count": len(events),
            "skipped_count": len(skipped),
            "extension_counts": dict(ext_counts.most_common()),
            "tag_counts": dict(tag_counts.most_common()),
        },
        "events": sorted(events.values(), key=lambda item: (item["date_hint"] or "9999-99-99", item["title"])),
        "files": sorted(files, key=lambda item: item["decoded_relative_path"]),
        "skipped": skipped,
    }


def write_summary(index: dict) -> None:
    lines = [
        "# Inbox Event Index",
        "",
        f"- Generated: {index['generated_at']}",
        f"- Inbox root: `{index['inbox_root']}`",
        f"- Files indexed: {index['stats']['file_count']}",
        f"- Events indexed: {index['stats']['event_count']}",
        f"- Skipped temp/system files: {index['stats']['skipped_count']}",
        "",
        "## Tags",
    ]
    for tag, count in index["stats"]["tag_counts"].items():
        lines.append(f"- {tag}: {count}")

    lines.extend(["", "## Extensions"])
    for ext, count in list(index["stats"]["extension_counts"].items())[:30]:
        lines.append(f"- {ext}: {count}")

    grouped: dict[str, list[dict]] = defaultdict(list)
    for event in index["events"]:
        year_month = (event["date_hint"] or "No date")[:7]
        grouped[year_month].append(event)

    lines.extend(["", "## Events"])
    for group in sorted(grouped.keys()):
        lines.extend(["", f"### {group}"])
        for event in grouped[group]:
            tags = ", ".join(event["tags"]) if event["tags"] else "untagged"
            extensions = ", ".join(f"{k}:{v}" for k, v in list(event["extensions"].items())[:6])
            lines.append(f"- **{event['title']}**")
            lines.append(f"  - date: {event['date_hint'] or 'unknown'}")
            lines.append(f"  - files: {event['file_count']}; size: {event['total_size_bytes']} bytes; extensions: {extensions}")
            lines.append(f"  - tags: {tags}")
            lines.append("  - notable:")
            for path in event["notable_files"][:8]:
                lines.append(f"    - `{path}`")

    (REFERENCE_DIR / "inbox_event_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
    index = build_index()
    (REFERENCE_DIR / "inbox_event_index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_summary(index)
    print(f"Indexed {index['stats']['file_count']} files in {index['stats']['event_count']} events.")
    print(REFERENCE_DIR / "inbox_event_summary.md")
    print(REFERENCE_DIR / "inbox_event_index.json")


if __name__ == "__main__":
    main()
