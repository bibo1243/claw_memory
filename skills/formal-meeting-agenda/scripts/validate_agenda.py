#!/usr/bin/env python3
"""Validate the structural contract of a formal meeting agenda DOCX."""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}
W = f"{{{W_NS}}}"
REQUIRED_PARTS = {
    "[Content_Types].xml",
    "word/document.xml",
    "word/styles.xml",
    "word/numbering.xml",
}
REQUIRED_HEADINGS = ("追蹤事項", "報告及討論事項", "臨時動議")
FAKE_OUTLINE_RE = re.compile(
    r"^(?:[壹貳參肆伍陸柒捌玖拾]+、|[一二三四五六七八九十]+、|"
    r"（[一二三四五六七八九十]+）|\d+[.、]|\(\d+\)|（\d+）)"
)


def paragraph_text(element: ET.Element) -> str:
    return "".join(
        node.text or "" for node in element.iter(W + "t")
    ).strip()


def has_num_pr(paragraph: ET.Element) -> bool:
    return paragraph.find("./w:pPr/w:numPr", NS) is not None


def table_rows(table: ET.Element) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in table.findall("./w:tr", NS):
        cells: list[str] = []
        for cell in row.findall("./w:tc", NS):
            values = [
                paragraph_text(p)
                for p in cell.findall(".//w:p", NS)
                if paragraph_text(p)
            ]
            cells.append("\n".join(values))
        rows.append(cells)
    return rows


def normalize_header(value: str) -> str:
    return re.sub(r"[\s/／]", "", value)


def validate(
    path: Path,
    expected_title: str | None,
    expected_date: str | None,
    required_headings: list[str],
    skip_tracking_table_check: bool,
    tracking_headers: list[str],
    expected_tracking_items: int | None,
    tracking_items: list[str],
    agenda_items: list[str],
) -> dict:
    failures: list[str] = []
    warnings: list[str] = []
    facts: dict[str, object] = {}

    if not path.is_file():
        return {
            "ok": False,
            "path": str(path),
            "failures": ["file does not exist"],
            "warnings": [],
            "facts": {},
        }

    try:
        with ZipFile(path) as archive:
            bad_member = archive.testzip()
            names = set(archive.namelist())
            missing_parts = sorted(REQUIRED_PARTS - names)
            if bad_member:
                failures.append(f"corrupt ZIP member: {bad_member}")
            if missing_parts:
                failures.append("missing package parts: " + ", ".join(missing_parts))
            if "word/document.xml" not in names:
                return {
                    "ok": False,
                    "path": str(path.resolve()),
                    "failures": failures,
                    "warnings": warnings,
                    "facts": facts,
                }
            root = ET.fromstring(archive.read("word/document.xml"))
    except (BadZipFile, OSError, ET.ParseError) as error:
        return {
            "ok": False,
            "path": str(path),
            "failures": [f"cannot read DOCX: {error}"],
            "warnings": [],
            "facts": {},
        }

    body = root.find("./w:body", NS)
    if body is None:
        failures.append("document has no w:body")
        return {
            "ok": False,
            "path": str(path.resolve()),
            "failures": failures,
            "warnings": warnings,
            "facts": facts,
        }

    body_paragraphs = [child for child in body if child.tag == W + "p"]
    body_texts = [paragraph_text(paragraph) for paragraph in body_paragraphs]
    all_text = "\n".join(body_texts)
    numbered = [
        paragraph for paragraph in body_paragraphs if has_num_pr(paragraph)
    ]
    facts["body_paragraphs"] = len(body_paragraphs)
    facts["numbered_body_paragraphs"] = len(numbered)

    opening_text = "\n".join(text for text in body_texts[:6] if text)
    if expected_title:
        if expected_title not in opening_text:
            failures.append(f"expected title not found: {expected_title}")
    elif "議程" not in opening_text:
        failures.append("no agenda title containing 議程 found in opening paragraphs")
    if expected_date and expected_date not in all_text:
        failures.append(f"expected date not found: {expected_date}")

    for heading in required_headings:
        matches = [
            paragraph
            for paragraph in body_paragraphs
            if paragraph_text(paragraph) == heading
        ]
        if not matches:
            failures.append(f"missing required heading: {heading}")
        elif not all(has_num_pr(paragraph) for paragraph in matches):
            failures.append(f"required heading lacks w:numPr: {heading}")

    if len(numbered) < 4:
        failures.append("too few numbered body paragraphs")

    for paragraph in numbered:
        text = paragraph_text(paragraph)
        if FAKE_OUTLINE_RE.match(text):
            failures.append(f"manual outline prefix in numbered paragraph: {text}")
        if re.match(r"^- L\d+:", text):
            failures.append(f"Markdown outline marker found: {text}")

    tables = [child for child in body if child.tag == W + "tbl"]
    facts["tables"] = len(tables)
    rows = table_rows(tables[0]) if tables else []

    facts["tracking_table_rows"] = len(rows)
    facts["tracking_items"] = max(0, len(rows) - 1)
    if not skip_tracking_table_check:
        if not tables:
            failures.append("missing tracking table")
        elif rows:
            expected_headers = tuple(
                normalize_header(header) for header in tracking_headers
            )
            actual_headers = tuple(normalize_header(cell) for cell in rows[0])
            if len(actual_headers) != len(expected_headers):
                failures.append(
                    "tracking column count mismatch: expected "
                    f"{len(expected_headers)}, found {len(actual_headers)}"
                )
            elif actual_headers != expected_headers:
                failures.append(
                    "unexpected tracking headers: " + " | ".join(rows[0])
                )
            for index, row in enumerate(rows[1:], start=1):
                if len(row) != len(expected_headers):
                    failures.append(
                        f"tracking row {index} does not have "
                        f"{len(expected_headers)} columns"
                    )
                elif any(not cell.strip() for cell in row):
                    failures.append(f"tracking row {index} has an empty cell")

        if (
            expected_tracking_items is not None
            and max(0, len(rows) - 1) != expected_tracking_items
        ):
            failures.append(
                "tracking item count mismatch: expected "
                f"{expected_tracking_items}, found {max(0, len(rows) - 1)}"
            )

    table_text = "\n".join(cell for row in rows for cell in row)
    for item in tracking_items:
        if item not in table_text:
            failures.append(f"tracking item not found in table: {item}")
    for item in agenda_items:
        if item not in all_text:
            failures.append(f"agenda item not found in body outline: {item}")

    if "待確認" in all_text or "待確認" in table_text:
        warnings.append("document contains 待確認")

    return {
        "ok": not failures,
        "path": str(path.resolve()),
        "failures": failures,
        "warnings": warnings,
        "facts": facts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate a formal meeting agenda DOCX."
    )
    parser.add_argument("path", type=Path)
    parser.add_argument("--expected-title")
    parser.add_argument("--expected-date")
    parser.add_argument(
        "--required-heading",
        action="append",
        help="Exact numbered heading required in the document. Repeat as needed.",
    )
    parser.add_argument(
        "--skip-tracking-table-check",
        action="store_true",
        help="Use for approved agenda formats that intentionally have no tracking table.",
    )
    parser.add_argument(
        "--tracking-headers",
        default="單位,項目/內容,執行狀況",
        help="Comma-separated expected tracking table headers.",
    )
    parser.add_argument("--expected-tracking-items", type=int)
    parser.add_argument("--tracking-item", action="append", default=[])
    parser.add_argument("--agenda-item", action="append", default=[])
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    required_headings = args.required_heading or list(REQUIRED_HEADINGS)
    tracking_headers = [
        value.strip() for value in args.tracking_headers.split(",") if value.strip()
    ]
    if not tracking_headers and not args.skip_tracking_table_check:
        parser.error("--tracking-headers cannot be empty")
    if args.skip_tracking_table_check and (
        args.expected_tracking_items is not None or args.tracking_item
    ):
        parser.error(
            "--skip-tracking-table-check cannot be combined with tracking item checks"
        )

    result = validate(
        args.path,
        args.expected_title,
        args.expected_date,
        required_headings,
        args.skip_tracking_table_check,
        tracking_headers,
        args.expected_tracking_items,
        args.tracking_item,
        args.agenda_item,
    )

    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"{status}: {result['path']}")
        for key, value in result["facts"].items():
            print(f"  {key}: {value}")
        for warning in result["warnings"]:
            print(f"  WARNING: {warning}")
        for failure in result["failures"]:
            print(f"  ERROR: {failure}", file=sys.stderr)

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
