#!/usr/bin/env python3
"""Safely sync the metric piping sheet from a filled workbook into a blank template.

Use only when source and template belong to the same workbook family.
The script preserves media/drawings by replacing only the OOXML parts required for
the metric sheet payload, workbook metadata, and style table.
"""

from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path


REQUIRED_PARTS = (
    "xl/worksheets/sheet7.xml",
    "xl/workbook.xml",
    "xl/styles.xml",
)

OPTIONAL_PARTS = (
    "xl/sharedStrings.xml",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Copy the filled '公制管径' sheet payload from a source workbook into a "
            "copy of a blank template workbook while preserving drawings/media."
        )
    )
    parser.add_argument("--source", required=True, help="Filled workbook path")
    parser.add_argument("--template", required=True, help="Blank template workbook path")
    parser.add_argument("--output", required=True, help="Output workbook path")
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Reopen the output workbook with openpyxl and print a short summary",
    )
    return parser.parse_args()


def load_part_map(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path, "r") as zf:
        return {name: zf.read(name) for name in zf.namelist()}


def sync_workbook(source: Path, template: Path, output: Path) -> None:
    shutil.copyfile(template, output)

    source_parts = load_part_map(source)
    output_parts = load_part_map(output)

    for part in REQUIRED_PARTS:
        if part not in source_parts:
            raise FileNotFoundError(f"Missing required OOXML part in source workbook: {part}")

    replaced_parts = set(REQUIRED_PARTS)
    for part in OPTIONAL_PARTS:
        if part in source_parts:
            replaced_parts.add(part)

    preserved = {
        name: data for name, data in output_parts.items() if name not in replaced_parts
    }

    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in preserved.items():
            zf.writestr(name, data)
        for part in REQUIRED_PARTS:
            zf.writestr(part, source_parts[part])
        for part in OPTIONAL_PARTS:
            if part in source_parts:
                zf.writestr(part, source_parts[part])


def verify_output(path: Path) -> None:
    try:
        from openpyxl import load_workbook
    except Exception as exc:  # pragma: no cover - best effort check
        print(f"verify skipped: openpyxl unavailable ({exc})")
        return

    wb = load_workbook(path, data_only=True)
    ws = wb["公制管径"]
    print(f"verified workbook: {path}")
    print(f"doc_no: {ws.cell(1, 3).value}")
    print(f"max_row: {ws.max_row}")

    with zipfile.ZipFile(path, "r") as zf:
        media = len([n for n in zf.namelist() if n.startswith("xl/media/")])
        drawings = len([n for n in zf.namelist() if n.startswith("xl/drawings/")])
    print(f"zip media entries: {media}")
    print(f"zip drawing entries: {drawings}")


def main() -> None:
    args = parse_args()
    source = Path(args.source).expanduser().resolve()
    template = Path(args.template).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()

    sync_workbook(source, template, output)
    print(f"synced metric sheet to: {output}")

    if args.verify:
        verify_output(output)


if __name__ == "__main__":
    main()
