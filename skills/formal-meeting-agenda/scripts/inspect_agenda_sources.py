#!/usr/bin/env python3
"""Inspect DOCX/text meeting sources without changing them."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}
W = f"{{{W_NS}}}"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def paragraph_text(element: ET.Element) -> str:
    pieces: list[str] = []
    for node in element.iter():
        if node.tag == W + "t" and node.text:
            pieces.append(node.text)
        elif node.tag == W + "tab":
            pieces.append("\t")
        elif node.tag in {W + "br", W + "cr"}:
            pieces.append("\n")
    return "".join(pieces).strip()


def numbering_info(paragraph: ET.Element) -> dict[str, str | None] | None:
    num_pr = paragraph.find("./w:pPr/w:numPr", NS)
    if num_pr is None:
        return None
    num_id = num_pr.find("./w:numId", NS)
    ilvl = num_pr.find("./w:ilvl", NS)
    return {
        "num_id": num_id.get(W + "val") if num_id is not None else None,
        "level": ilvl.get(W + "val") if ilvl is not None else None,
    }


def inspect_docx(path: Path) -> dict:
    with ZipFile(path) as archive:
        xml = archive.read("word/document.xml")
    root = ET.fromstring(xml)
    body = root.find("./w:body", NS)
    if body is None:
        raise ValueError("word/document.xml has no w:body")

    paragraphs: list[dict] = []
    tables: list[dict] = []
    paragraph_index = 0
    table_index = 0

    for child in body:
        if child.tag == W + "p":
            text = paragraph_text(child)
            if text:
                paragraphs.append(
                    {
                        "index": paragraph_index,
                        "text": text,
                        "numbering": numbering_info(child),
                    }
                )
            paragraph_index += 1
        elif child.tag == W + "tbl":
            rows: list[list[str]] = []
            for row in child.findall("./w:tr", NS):
                cells = [
                    " / ".join(
                        text
                        for p in cell.findall(".//w:p", NS)
                        if (text := paragraph_text(p))
                    )
                    for cell in row.findall("./w:tc", NS)
                ]
                rows.append(cells)
            tables.append({"index": table_index, "rows": rows})
            table_index += 1

    return {
        "path": str(path.resolve()),
        "kind": "docx",
        "sha256": sha256(path),
        "paragraph_count": paragraph_index,
        "numbered_paragraph_count": sum(
            1 for item in paragraphs if item["numbering"] is not None
        ),
        "paragraphs": paragraphs,
        "tables": tables,
    }


def inspect_text(path: Path) -> dict:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = [
        {"index": index, "text": line.strip(), "numbering": None}
        for index, line in enumerate(text.splitlines())
        if line.strip()
    ]
    return {
        "path": str(path.resolve()),
        "kind": path.suffix.lower().lstrip(".") or "text",
        "sha256": sha256(path),
        "paragraph_count": len(lines),
        "numbered_paragraph_count": 0,
        "paragraphs": lines,
        "tables": [],
    }


def normalized_keywords(raw_values: list[str]) -> list[str]:
    keywords: list[str] = []
    for raw in raw_values:
        keywords.extend(part.strip() for part in raw.split(",") if part.strip())
    return keywords


def add_matches(result: dict, keywords: list[str], context: int) -> None:
    if not keywords:
        result["matches"] = []
        return

    lowered = [keyword.casefold() for keyword in keywords]
    entries = result["paragraphs"]
    matched_indices: set[int] = set()
    for position, entry in enumerate(entries):
        haystack = entry["text"].casefold()
        if any(keyword in haystack for keyword in lowered):
            start = max(0, position - context)
            end = min(len(entries), position + context + 1)
            matched_indices.update(range(start, end))

    matches = [entries[index] for index in sorted(matched_indices)]
    for table in result["tables"]:
        for row_index, row in enumerate(table["rows"]):
            text = " | ".join(row)
            if any(keyword in text.casefold() for keyword in lowered):
                matches.append(
                    {
                        "table": table["index"],
                        "row": row_index,
                        "text": text,
                        "numbering": None,
                    }
                )
    result["matches"] = matches


def print_human(result: dict, keywords: list[str], limit: int) -> None:
    print(f"FILE: {result['path']}")
    print(
        "TYPE: {kind}  SHA256: {sha256}  PARAGRAPHS: {paragraph_count}  "
        "NUMBERED: {numbered_paragraph_count}  TABLES: {tables}".format(
            kind=result["kind"],
            sha256=result["sha256"],
            paragraph_count=result["paragraph_count"],
            numbered_paragraph_count=result["numbered_paragraph_count"],
            tables=len(result["tables"]),
        )
    )
    entries = result["matches"] if keywords else result["paragraphs"]
    label = "MATCHES" if keywords else "CONTENT"
    print(f"{label}:")
    for entry in entries[:limit]:
        if "table" in entry:
            prefix = f"T{entry['table']}R{entry['row']}"
        else:
            prefix = f"P{entry['index']}"
        number = entry.get("numbering")
        number_text = (
            f" numId={number['num_id']} ilvl={number['level']}" if number else ""
        )
        print(f"  {prefix}{number_text}: {entry['text']}")
    if len(entries) > limit:
        print(f"  ... {len(entries) - limit} more entries omitted")

    for table in result["tables"]:
        print(f"TABLE {table['index']}: {len(table['rows'])} rows")
        for row_index, row in enumerate(table["rows"][:limit]):
            print(f"  R{row_index}: {' | '.join(row)}")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect formal-meeting agenda sources."
    )
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument(
        "--keywords",
        action="append",
        default=[],
        help="Comma-separated keywords. Repeat for additional groups.",
    )
    parser.add_argument("--context", type=int, default=1)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    keywords = normalized_keywords(args.keywords)
    results: list[dict] = []
    errors: list[str] = []

    for path in args.paths:
        try:
            if not path.is_file():
                raise FileNotFoundError(path)
            if path.suffix.lower() == ".docx":
                result = inspect_docx(path)
            else:
                result = inspect_text(path)
            add_matches(result, keywords, max(0, args.context))
            results.append(result)
        except (OSError, BadZipFile, KeyError, ET.ParseError, ValueError) as error:
            errors.append(f"{path}: {error}")

    if args.as_json:
        print(
            json.dumps(
                {"keywords": keywords, "results": results, "errors": errors},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for result in results:
            print_human(result, keywords, max(1, args.limit))
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
