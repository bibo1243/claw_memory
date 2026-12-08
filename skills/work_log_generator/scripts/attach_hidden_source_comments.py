#!/usr/bin/env python3
"""
Move visible 「資料來源：...」 paragraphs in a work-log DOCX into Word comments
anchored on the small date suffix in the left title cell.

This keeps the formal document visually clean while preserving source metadata
inside comments.
"""

from __future__ import annotations

import argparse
import shutil
from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree as ET


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = {"w": W_NS}


def w_tag(name: str) -> str:
    return f"{{{W_NS}}}{name}"


def r_tag(name: str) -> str:
    return f"{{{R_NS}}}{name}"


def p_tag(name: str) -> str:
    return f"{{{P_NS}}}{name}"


def paragraph_text(paragraph: ET._Element) -> str:
    return "".join(paragraph.xpath(".//w:t/text()", namespaces=NS)).strip()


def ensure_comments_part(parts: dict[str, bytes]) -> tuple[ET._Element, str]:
    comments_path = "word/comments.xml"
    rels_path = "word/_rels/document.xml.rels"
    content_types_path = "[Content_Types].xml"

    if comments_path in parts:
        comments_root = ET.fromstring(parts[comments_path])
    else:
        comments_root = ET.Element(w_tag("comments"), nsmap={"w": W_NS})

    rels_root = ET.fromstring(parts[rels_path])
    comment_rel_type = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"
    existing_rel = rels_root.xpath(
        './pr:Relationship[@Type=$t]',
        namespaces={"pr": P_NS},
        t=comment_rel_type,
    )
    if existing_rel:
        comments_rid = existing_rel[0].get("Id")
    else:
        used_ids = {
            int(rel.get("Id")[3:])
            for rel in rels_root.xpath("./pr:Relationship", namespaces={"pr": P_NS})
            if rel.get("Id", "").startswith("rId") and rel.get("Id")[3:].isdigit()
        }
        next_id = 1
        while next_id in used_ids:
            next_id += 1
        comments_rid = f"rId{next_id}"
        rel = ET.Element(p_tag("Relationship"))
        rel.set("Id", comments_rid)
        rel.set("Type", comment_rel_type)
        rel.set("Target", "comments.xml")
        rels_root.append(rel)
        parts[rels_path] = ET.tostring(
            rels_root, encoding="UTF-8", xml_declaration=True, standalone="yes"
        )

    content_root = ET.fromstring(parts[content_types_path])
    comment_content_type = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"
    )
    exists = content_root.xpath(
        './ct:Override[@PartName="/word/comments.xml"]',
        namespaces={"ct": "http://schemas.openxmlformats.org/package/2006/content-types"},
    )
    if not exists:
        override = ET.Element(
            "{http://schemas.openxmlformats.org/package/2006/content-types}Override"
        )
        override.set("PartName", "/word/comments.xml")
        override.set("ContentType", comment_content_type)
        content_root.append(override)
        parts[content_types_path] = ET.tostring(
            content_root, encoding="UTF-8", xml_declaration=True, standalone="yes"
        )

    return comments_root, comments_rid


def next_comment_id(comments_root: ET._Element) -> int:
    ids = []
    for c in comments_root.xpath("./w:comment", namespaces=NS):
        try:
            ids.append(int(c.get(w_tag("id")) or c.get("id")))
        except (TypeError, ValueError):
            continue
    return (max(ids) + 1) if ids else 0


def build_comment(comment_id: int, text: str) -> ET._Element:
    comment = ET.Element(w_tag("comment"))
    comment.set(w_tag("id"), str(comment_id))
    comment.set(w_tag("author"), "Codex")
    comment.set(w_tag("initials"), "C")
    comment.set(w_tag("date"), datetime.now(timezone.utc).replace(microsecond=0).isoformat())

    p = ET.SubElement(comment, w_tag("p"))
    ppr = ET.SubElement(p, w_tag("pPr"))
    ET.SubElement(ppr, w_tag("pStyle")).set(w_tag("val"), "CommentText")
    r = ET.SubElement(p, w_tag("r"))
    rpr = ET.SubElement(r, w_tag("rPr"))
    ET.SubElement(rpr, w_tag("rStyle")).set(w_tag("val"), "CommentReference")
    ET.SubElement(r, w_tag("annotationRef"))

    r2 = ET.SubElement(p, w_tag("r"))
    r2pr = ET.SubElement(r2, w_tag("rPr"))
    ET.SubElement(r2pr, w_tag("sz")).set(w_tag("val"), "16")
    ET.SubElement(r2pr, w_tag("szCs")).set(w_tag("val"), "16")
    t = ET.SubElement(r2, w_tag("t"))
    t.text = f"資料來源：{text}"
    return comment


def build_comment_reference_run(comment_id: int) -> ET._Element:
    run = ET.Element(w_tag("r"))
    rpr = ET.SubElement(run, w_tag("rPr"))
    ET.SubElement(rpr, w_tag("rStyle")).set(w_tag("val"), "CommentReference")
    ref = ET.SubElement(run, w_tag("commentReference"))
    ref.set(w_tag("id"), str(comment_id))
    return run


def find_date_runs(title_paragraph: ET._Element) -> tuple[ET._Element, ET._Element] | None:
    runs = [child for child in title_paragraph if child.tag == w_tag("r")]
    if not runs:
        return None

    date_like = []
    for run in runs[::-1]:
        text = "".join(run.xpath(".//w:t/text()", namespaces=NS)).strip()
        if text in {"", " "}:
            continue
        if text.startswith("（") and text.endswith("）"):
            date_like.append(run)
            continue
        if text.startswith("-") and text.count(".") == 2:
            date_like.append(run)
            continue
        break

    if not date_like:
        return None
    date_like.reverse()
    return date_like[0], date_like[-1]


def insert_comment_anchor(title_paragraph: ET._Element, comment_id: int) -> bool:
    date_runs = find_date_runs(title_paragraph)
    if not date_runs:
        return False
    start_run, end_run = date_runs

    start = ET.Element(w_tag("commentRangeStart"))
    start.set(w_tag("id"), str(comment_id))
    end = ET.Element(w_tag("commentRangeEnd"))
    end.set(w_tag("id"), str(comment_id))
    ref_run = build_comment_reference_run(comment_id)

    start_run.addprevious(start)
    end_run.addnext(end)
    end.addnext(ref_run)
    return True


def convert_docx(path: Path, create_backup: bool = True) -> tuple[int, Path | None]:
    if create_backup:
        backup = path.with_name(
            f"{path.stem}_backup_before_hidden_source_comments_{datetime.now().strftime('%Y%m%d_%H%M%S')}{path.suffix}"
        )
        shutil.copy2(path, backup)
    else:
        backup = None

    raw_parts: dict[str, bytes] = {}
    with ZipFile(path, "r") as zin:
        for name in zin.namelist():
            raw_parts[name] = zin.read(name)

    document_root = ET.fromstring(raw_parts["word/document.xml"])
    comments_root, _comments_rid = ensure_comments_part(raw_parts)
    comment_id = next_comment_id(comments_root)

    table = document_root.xpath(".//w:tbl[1]", namespaces=NS)
    if not table:
        raise RuntimeError("No work-log table found in document.")
    rows = table[0].xpath("./w:tr", namespaces=NS)

    changed = 0
    for tr in rows:
        cells = tr.xpath("./w:tc", namespaces=NS)
        if len(cells) < 3:
            continue
        source_cell = cells[2]
        source_paragraphs = [
            p
            for p in source_cell.xpath("./w:p", namespaces=NS)
            if paragraph_text(p).startswith("資料來源：")
        ]
        if not source_paragraphs:
            continue

        source_text = " / ".join(
            paragraph_text(p).replace("資料來源：", "", 1).strip() for p in source_paragraphs
        )
        if not source_text:
            continue

        title_paragraphs = cells[0].xpath("./w:p", namespaces=NS)
        if not title_paragraphs:
            continue

        for p in source_paragraphs:
            source_cell.remove(p)

        this_id = comment_id
        comment_id += 1
        comments_root.append(build_comment(this_id, source_text))
        if insert_comment_anchor(title_paragraphs[0], this_id):
            changed += 1

    raw_parts["word/document.xml"] = ET.tostring(
        document_root, encoding="UTF-8", xml_declaration=True, standalone="yes"
    )
    raw_parts["word/comments.xml"] = ET.tostring(
        comments_root, encoding="UTF-8", xml_declaration=True, standalone="yes"
    )

    buf = BytesIO()
    with ZipFile(buf, "w", compression=ZIP_DEFLATED) as zout:
        for name, data in raw_parts.items():
            zout.writestr(name, data)
    path.write_bytes(buf.getvalue())
    return changed, backup


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx_path")
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args()

    path = Path(args.docx_path).expanduser().resolve()
    changed, backup = convert_docx(path, create_backup=not args.no_backup)
    print(f"Updated comments for {changed} item(s): {path}")
    if backup:
        print(f"Backup: {backup}")


if __name__ == "__main__":
    main()
