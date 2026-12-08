#!/usr/bin/env python3
"""Build a formal agenda from the skill's fixed fallback DOCX template."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

try:
    from docx import Document
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
except ImportError as error:  # pragma: no cover - environment diagnostic
    raise SystemExit(
        "python-docx is required. Run this script with the documents workspace "
        f"dependency runtime. Original error: {error}"
    )

TEMPLATE_SHA256 = "9012c988cf9d060716f81116e46f150038306a5db3bbe8b329a2d330746385ec"
SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATE = SKILL_DIR / "assets" / "formal-meeting-agenda-template.docx"
VALIDATOR = Path(__file__).with_name("validate_agenda.py")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_prefixed(value: str, prefix: str) -> str:
    label_chars = [
        character
        for character in prefix
        if not character.isspace() and character not in "：:"
    ]
    pattern = (
        r"^\s*"
        + r"\s*".join(re.escape(character) for character in label_chars)
        + r"\s*[：:]?\s*"
    )
    remainder, count = re.subn(pattern, "", value, count=1)
    return prefix + (remainder if count else value.strip())


def replace_paragraph_text(paragraph: Paragraph, text: str) -> None:
    source_rpr = None
    for run in paragraph.runs:
        if run._r.rPr is not None:
            source_rpr = deepcopy(run._r.rPr)
            break

    for run in list(paragraph.runs):
        paragraph._p.remove(run._r)

    run = paragraph.add_run(text)
    if source_rpr is not None:
        if run._r.rPr is not None:
            run._r.remove(run._r.rPr)
        run._r.insert(0, source_rpr)


def validate_spec(spec: dict) -> None:
    if not isinstance(spec.get("meeting"), dict):
        raise ValueError("spec.meeting must be an object")
    if not isinstance(spec.get("tracking_items"), list):
        raise ValueError("spec.tracking_items must be an array")
    if not isinstance(spec.get("agenda_groups"), list):
        raise ValueError("spec.agenda_groups must be an array")

    required_meeting = {
        "organization",
        "title",
        "time",
        "location",
        "chair",
        "attendance_lines",
        "observer",
        "leave",
    }
    missing = required_meeting - set(spec["meeting"])
    if missing:
        raise ValueError("missing meeting fields: " + ", ".join(sorted(missing)))
    if len(spec["meeting"]["attendance_lines"]) > 4:
        raise ValueError("meeting.attendance_lines supports at most 4 lines")

    for index, item in enumerate(spec["tracking_items"]):
        required = {"unit", "title", "current_follow_up", "status"}
        missing = required - set(item)
        if missing:
            raise ValueError(
                f"tracking_items[{index}] missing: " + ", ".join(sorted(missing))
            )

    for index, group in enumerate(spec["agenda_groups"]):
        if not group.get("unit") or not isinstance(group.get("items"), list):
            raise ValueError(
                f"agenda_groups[{index}] requires unit and items array"
            )
        if not group["items"]:
            raise ValueError(f"agenda_groups[{index}].items cannot be empty")


def find_body_paragraph(doc, exact_text: str) -> Paragraph:
    matches = [p for p in doc.paragraphs if p.text.strip() == exact_text]
    if len(matches) != 1:
        raise ValueError(
            f"expected exactly one paragraph {exact_text!r}, found {len(matches)}"
        )
    return matches[0]


def clone_paragraph(template_element, parent) -> Paragraph:
    cloned = deepcopy(template_element)
    return Paragraph(cloned, parent)


def set_cell_lines(cell, lines: list[str]) -> None:
    cell.text = ""
    first = cell.paragraphs[0]
    replace_paragraph_text(first, lines[0] if lines else "")
    for line in lines[1:]:
        paragraph = cell.add_paragraph()
        replace_paragraph_text(paragraph, line)


def build(template: Path, spec_path: Path, output: Path) -> None:
    actual_hash = sha256(template)
    if actual_hash != TEMPLATE_SHA256:
        raise ValueError(
            "template SHA-256 mismatch; fixed builder only supports the bundled "
            f"template. Expected {TEMPLATE_SHA256}, found {actual_hash}"
        )

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    validate_spec(spec)
    meeting = spec["meeting"]

    output.parent.mkdir(parents=True, exist_ok=True)
    if output.resolve() == template.resolve():
        raise ValueError("output must differ from template")
    shutil.copy2(template, output)
    doc = Document(output)

    if len(doc.paragraphs) != 29 or len(doc.tables) != 1:
        raise ValueError("bundled template structure no longer matches contract")
    if doc.paragraphs[1].text.strip() != "組織督導會議議程":
        raise ValueError("unexpected bundled template title slot")

    attendance_values = [
        line for line in meeting["attendance_lines"] if str(line).strip()
    ]
    if not attendance_values:
        attendance_values = ["待確認"]
    attendance = attendance_values + [""] * 4
    attendance_paragraphs = [doc.paragraphs[index] for index in range(5, 9)]
    header_values = {
        0: meeting["organization"],
        1: meeting["title"],
        2: ensure_prefixed(meeting["time"], "時    間："),
        3: ensure_prefixed(meeting["location"], "地    點："),
        4: ensure_prefixed(meeting["chair"], "主    席："),
        5: ensure_prefixed(attendance[0], "出    席：") if attendance[0] else "出    席：",
        6: attendance[1],
        7: attendance[2],
        8: attendance[3],
        9: ensure_prefixed(meeting["observer"], "列    席："),
        10: ensure_prefixed(meeting["leave"], "請    假："),
    }
    for index, value in header_values.items():
        replace_paragraph_text(doc.paragraphs[index], value)
    for paragraph in attendance_paragraphs[len(attendance_values) :]:
        paragraph._p.getparent().remove(paragraph._p)

    table = doc.tables[0]
    if len(table.columns) != 3 or len(table.rows) < 2:
        raise ValueError("unexpected tracking table structure")
    row_template = deepcopy(table.rows[1]._tr)
    for row in list(table.rows[1:]):
        table._tbl.remove(row._tr)

    for item in spec["tracking_items"]:
        table._tbl.append(deepcopy(row_template))
        row = table.rows[-1]
        detail_lines = [item["title"]]
        if item.get("source"):
            detail_lines.append("來源：" + item["source"])
        if item.get("previous_decision"):
            detail_lines.append("前次決議：" + item["previous_decision"])
        detail_lines.append("本次追蹤：" + item["current_follow_up"])
        set_cell_lines(row.cells[0], [item["unit"]])
        set_cell_lines(row.cells[1], detail_lines)
        set_cell_lines(row.cells[2], [item["status"]])

    report_heading = find_body_paragraph(doc, "報告事項：")
    temporary_motion = find_body_paragraph(doc, "臨時動議")

    report_position = list(doc._body._body).index(report_heading._p)
    motion_position = list(doc._body._body).index(temporary_motion._p)
    editable_elements = list(doc._body._body)[report_position + 1 : motion_position]
    editable_paragraphs = [
        element for element in editable_elements if element.tag == qn("w:p")
    ]
    unit_template = next(
        (
            element
            for element in editable_paragraphs
            if element.find("./w:pPr/w:numPr/w:ilvl[@w:val='0']", namespaces=element.nsmap)
            is not None
        ),
        None,
    )
    item_template = next(
        (
            element
            for element in editable_paragraphs
            if element.find("./w:pPr/w:numPr/w:ilvl[@w:val='3']", namespaces=element.nsmap)
            is not None
        ),
        None,
    )
    if unit_template is None or item_template is None:
        raise ValueError("cannot locate unit/item numbering templates")

    for element in editable_elements:
        doc._body._body.remove(element)

    for group in spec["agenda_groups"]:
        unit_paragraph = clone_paragraph(unit_template, doc._body)
        replace_paragraph_text(unit_paragraph, group["unit"])
        temporary_motion._p.addprevious(unit_paragraph._p)
        for text in group["items"]:
            item_paragraph = clone_paragraph(item_template, doc._body)
            replace_paragraph_text(item_paragraph, text)
            temporary_motion._p.addprevious(item_paragraph._p)

    doc.save(output)

    command = [
        sys.executable,
        str(VALIDATOR),
        str(output),
        "--expected-tracking-items",
        str(len(spec["tracking_items"])),
    ]
    for item in spec["tracking_items"]:
        command.extend(["--tracking-item", item["title"]])
    for group in spec["agenda_groups"]:
        for item in group["items"]:
            command.extend(["--agenda-item", item])
    subprocess.run(command, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a DOCX from the fixed formal-meeting agenda template."
    )
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    args = parser.parse_args()

    try:
        build(args.template, args.spec, args.output)
    except (OSError, ValueError, json.JSONDecodeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
