#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def load_capture(path: Path, expected_count: int | None = None) -> tuple[dict, list[dict]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload.get("entries")
    if not isinstance(entries, list):
        raise SystemExit("capture.json has no entries list")
    if expected_count is not None and len(entries) != expected_count:
        raise SystemExit(f"capture count {len(entries)} != expected {expected_count}")
    indexes = [entry.get("index") for entry in entries]
    if indexes != list(range(1, len(entries) + 1)):
        raise SystemExit("capture indexes are not contiguous from 1")

    hashes: list[str] = []
    for entry in entries:
        content = entry.get("content")
        screenshot = entry.get("screenshot")
        if not isinstance(content, str) or not content:
            raise SystemExit(f"chat {entry['index']} has empty content")
        if not isinstance(screenshot, str) or not Path(screenshot).is_file():
            raise SystemExit(f"chat {entry['index']} screenshot is missing")
        digest = sha256_text(content)
        if entry.get("hash") and entry["hash"] != digest:
            raise SystemExit(f"chat {entry['index']} hash mismatch")
        hashes.append(digest)
    if len(set(hashes)) != len(entries):
        raise SystemExit("capture contains duplicate SHA-256 values")
    return payload, entries


def clean_provisional_title(raw: str) -> str:
    title = raw.split("|", 1)[0].strip()
    title = re.sub(r"^[•⑨]\s*", "", title)
    title = re.sub(r"\s*[（(][\d,]+[）)]\s*.*$", "", title).strip()
    return title


def command_verify(args: argparse.Namespace) -> None:
    _, entries = load_capture(Path(args.capture), args.expected_count)
    result = {
        "captured": len(entries),
        "uniqueHashes": len({sha256_text(entry["content"]) for entry in entries}),
        "totalChars": sum(len(entry["content"]) for entry in entries),
        "draftIndexes": [entry["index"] for entry in entries if entry.get("hasDraft")],
    }
    print(json.dumps(result, ensure_ascii=False))


def command_prepare_titles(args: argparse.Namespace) -> None:
    _, entries = load_capture(Path(args.capture))
    ocr_rows: dict[str, tuple[float, str]] = {}
    for line in Path(args.ocr).read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", 2)
        if len(parts) != 3:
            raise SystemExit(f"invalid OCR TSV row: {line[:80]}")
        ocr_rows[parts[0]] = (float(parts[1]), parts[2])

    titles = []
    for entry in entries:
        screenshot = Path(entry["screenshot"])
        confidence, raw = ocr_rows.get(screenshot.name, (0.0, "__ERR__"))
        provisional = clean_provisional_title(raw)
        suspicious = (
            confidence < 0.88
            or provisional in {"", "__ERR__"}
            or len(re.findall(r"[A-Za-z\u3400-\u9fff]", provisional)) < 2
            or bool(re.search(r"[|』凹迎四]$", provisional))
        )
        titles.append({
            "index": entry["index"],
            "title": provisional,
            "rawOcr": raw,
            "confidence": round(confidence, 4),
            "reviewed": False,
            "needsReview": suspicious,
            "screenshot": str(screenshot),
        })

    atomic_json(Path(args.output), {"schemaVersion": 1, "titles": titles})
    print(json.dumps({
        "titles": len(titles),
        "needsReview": [item["index"] for item in titles if item["needsReview"]],
        "output": str(Path(args.output)),
    }, ensure_ascii=False))


def load_titles(path: Path, expected_count: int) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    titles = payload.get("titles")
    if not isinstance(titles, list) or len(titles) != expected_count:
        raise SystemExit(f"title count does not equal {expected_count}")
    if [item.get("index") for item in titles] != list(range(1, expected_count + 1)):
        raise SystemExit("title indexes are not contiguous from 1")
    for item in titles:
        if not isinstance(item.get("title"), str) or not item["title"].strip():
            raise SystemExit(f"title {item.get('index')} is blank")
        if item.get("reviewed") is not True:
            raise SystemExit(f"title {item['index']} is not visually reviewed")
    return titles


def command_build(args: argparse.Namespace) -> None:
    _, entries = load_capture(Path(args.capture), args.expected_count)
    titles = load_titles(Path(args.titles), args.expected_count)
    title_values = [item["title"].strip() for item in titles]
    for required in args.require_title:
        if required not in title_values:
            raise SystemExit(f"required title is missing: {required}")

    hashes = [sha256_text(entry["content"]) for entry in entries]
    total_chars = sum(len(entry["content"]) for entry in entries)
    heading = args.heading or f"LINE 前 {args.expected_count} 筆完整對話紀錄"
    lines = [
        f"# {heading}",
        "",
        "- 起點：LINE 聊天清單最新第一筆",
        "- 走訪：安全邊界聚焦、`Cmd+A`、`Cmd+C`；目前 LINE 版本不論草稿狀態皆使用 `Tab → Down`",
        f"- 驗證：{len(entries)} 筆、{len(set(hashes))} 個不同 SHA-256、共 {total_chars:,} 字",
        "- 備註：LINE 剪貼簿採 Big5 文字，部分表情符號可能顯示為 `?`；圖片、貼圖與檔案以文字占位呈現",
        "",
        "## 對話索引",
        "",
        "| 序號 | 對話名稱 | 字數 | SHA-256 前 12 碼 | 標題畫面 |",
        "|---:|---|---:|---|---|",
    ]
    for entry, title, digest in zip(entries, titles, hashes):
        safe_title = title["title"].replace("|", "｜")
        lines.append(
            f"| {entry['index']:02d} | {safe_title} | {len(entry['content']):,} | "
            f"`{digest[:12]}` | [查看]({entry['screenshot']}) |"
        )

    lines.extend(["", "---", ""])
    for entry, title, digest in zip(entries, titles, hashes):
        state = "有草稿（Tab → Down）" if entry.get("hasDraft") else "空白（Tab → Down）"
        lines.extend([
            f"## {entry['index']:02d}. {title['title']}",
            "",
            f"- 原文字數：{len(entry['content']):,}",
            f"- SHA-256：`{digest}`",
            f"- [標題驗證畫面]({entry['screenshot']})",
            f"- 輸入框狀態：{state}",
            "",
            "````text",
            entry["content"].rstrip(),
            "````",
            "",
        ])

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    print(json.dumps({
        "output": str(output),
        "bytes": output.stat().st_size,
        "chapters": len(entries),
        "sha256": digest,
    }, ensure_ascii=False))


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Validate LINE captures, prepare titles, and build a verified Markdown archive")
    subparsers = root.add_subparsers(dest="command", required=True)

    verify = subparsers.add_parser("verify")
    verify.add_argument("--capture", required=True)
    verify.add_argument("--expected-count", required=True, type=int)
    verify.set_defaults(func=command_verify)

    prepare = subparsers.add_parser("prepare-titles")
    prepare.add_argument("--capture", required=True)
    prepare.add_argument("--ocr", required=True)
    prepare.add_argument("--output", required=True)
    prepare.set_defaults(func=command_prepare_titles)

    build = subparsers.add_parser("build")
    build.add_argument("--capture", required=True)
    build.add_argument("--titles", required=True)
    build.add_argument("--output", required=True)
    build.add_argument("--expected-count", required=True, type=int)
    build.add_argument("--require-title", action="append", default=[])
    build.add_argument("--heading")
    build.set_defaults(func=command_build)
    return root


def main() -> None:
    args = parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
