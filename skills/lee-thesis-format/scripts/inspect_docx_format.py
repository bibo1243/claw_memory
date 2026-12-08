#!/usr/bin/env python3
"""Inspect Lee thesis DOCX format rules.

This script reads OOXML directly. It does not modify the DOCX.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET


NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def q(tag: str) -> str:
    prefix, name = tag.split(":")
    return f"{{{NS[prefix]}}}{name}"


def val(el: ET.Element | None, attr: str = "w:val") -> str | None:
    if el is None:
        return None
    return el.get(q(attr))


def attrs(el: ET.Element | None) -> dict[str, str]:
    if el is None:
        return {}
    return {k.split("}")[-1]: v for k, v in el.attrib.items()}


def text_of(el: ET.Element) -> str:
    parts: list[str] = []
    for node in el.iter():
        if node.tag == q("w:t") and node.text:
            parts.append(node.text)
        elif node.tag == q("w:tab"):
            parts.append("\\t")
        elif node.tag == q("w:br"):
            parts.append(f"[{node.get(q('w:type')) or 'br'}]")
    return "".join(parts)


def instr_of(el: ET.Element) -> str:
    return "".join(node.text or "" for node in el.iter(q("w:instrText"))).strip()


def is_toc_instr(instr: str) -> bool:
    return re.search(r"(^|\s)TOC(\s|$)", instr.upper()) is not None


def twips_to_cm(raw: str | None) -> str:
    if raw is None:
        return ""
    try:
        return f"{int(raw) / 567:.2f}"
    except ValueError:
        return raw


def paragraph_props(p: ET.Element) -> tuple[str | None, str | None, str | None, str | None]:
    ppr = p.find("w:pPr", NS)
    if ppr is None:
        return None, None, None, None
    style = val(ppr.find("w:pStyle", NS))
    outline = val(ppr.find("w:outlineLvl", NS))
    num_pr = ppr.find("w:numPr", NS)
    ilvl = val(num_pr.find("w:ilvl", NS)) if num_pr is not None else None
    num_id = val(num_pr.find("w:numId", NS)) if num_pr is not None else None
    return style, outline, ilvl, num_id


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: inspect_docx_format.py /path/to/thesis.docx", file=sys.stderr)
        return 2

    path = Path(sys.argv[1]).expanduser()
    if not path.exists():
        print(f"Not found: {path}", file=sys.stderr)
        return 2

    with ZipFile(path) as zf:
        names = set(zf.namelist())
        doc = ET.fromstring(zf.read("word/document.xml"))
        settings = ET.fromstring(zf.read("word/settings.xml")) if "word/settings.xml" in names else None
        rels = ET.fromstring(zf.read("word/_rels/document.xml.rels")) if "word/_rels/document.xml.rels" in names else None

        body = doc.find("w:body", NS)
        if body is None:
            print("Invalid DOCX: missing word/body", file=sys.stderr)
            return 1

        paragraphs = body.findall("w:p", NS)
        tables = body.findall("w:tbl", NS)

        print(f"DOCX: {path}")
        print(f"paragraphs={len(paragraphs)} tables={len(tables)} drawings={len(list(doc.iter(q('w:drawing'))))}")

        toc_fields: list[tuple[int, str, str]] = []
        seq_fields: list[tuple[int, str, str]] = []
        chapters: list[tuple[int, str, str | None]] = []
        sections: list[tuple[int, str, str | None]] = []
        bad_outline: list[tuple[int, str | None, str | None, str | None, str | None, str]] = []
        outline_counts: Counter[str | None] = Counter()
        numbered_counts: Counter[tuple[str | None, str | None, str | None, str | None]] = Counter()

        for idx, p in enumerate(paragraphs, 1):
            style, outline, ilvl, num_id = paragraph_props(p)
            text = text_of(p).strip()
            instr = instr_of(p)

            if instr:
                if is_toc_instr(instr) or "PAGEREF" in instr.upper():
                    toc_fields.append((idx, instr, text[:120]))
                if "SEQ " in instr.upper():
                    seq_fields.append((idx, instr, text[:120]))

            outline_counts[outline] += 1
            if ilvl is not None or num_id is not None:
                numbered_counts[(style, outline, ilvl, num_id)] += 1

            if outline == "0":
                chapters.append((idx, text[:120], ilvl))
                if text and re.match(r"第[一二三四五六七八九十0-9]+節", text):
                    bad_outline.append((idx, style, outline, ilvl, num_id, text[:120]))
            elif outline == "1":
                sections.append((idx, text[:120], ilvl))
                if text and re.match(r"第[一二三四五六七八九十0-9]+章", text):
                    bad_outline.append((idx, style, outline, ilvl, num_id, text[:120]))
            elif outline not in (None, "8"):
                bad_outline.append((idx, style, outline, ilvl, num_id, text[:120]))

        print("\nOUTLINE COUNTS")
        for k, count in sorted(outline_counts.items(), key=lambda kv: str(kv[0])):
            print(f"outlineLvl={k}: {count}")

        print("\nMAIN TOC FIELDS")
        for idx, instr, text in toc_fields[:25]:
            if is_toc_instr(instr):
                if '\\c "' in instr:
                    marker = "OK-FIG/TABLE"
                else:
                    marker = "OK" if '\\o "1-2"' in instr else "CHECK"
                print(f"{marker} p{idx}: {instr} | {text}")

        main_toc = [instr for _, instr, _ in toc_fields if is_toc_instr(instr) and '\\c "' not in instr]
        if not any('\\o "1-2"' in instr for instr in main_toc):
            print("WARNING: main TOC does not show expected \\\\o \"1-2\" field.")
        if any('\\o "1-3"' in instr for instr in main_toc):
            print("WARNING: main TOC contains \\\\o \"1-3\"; change it to \\\\o \"1-2\" for this thesis.")

        print("\nCHAPTER CANDIDATES outlineLvl=0")
        for idx, text, ilvl in chapters[:80]:
            print(f"p{idx}: ilvl={ilvl} text={text}")

        print("\nSECTION CANDIDATES outlineLvl=1")
        for idx, text, ilvl in sections[:120]:
            print(f"p{idx}: ilvl={ilvl} text={text}")

        print("\nNUMBERING COMBOS")
        for (style, outline, ilvl, num_id), count in numbered_counts.most_common(30):
            print(f"count={count} style={style} outline={outline} ilvl={ilvl} numId={num_id}")

        print("\nSEQ FIELDS")
        for idx, instr, text in seq_fields:
            print(f"p{idx}: {instr} | {text}")

        print("\nSECTIONS")
        sects: list[tuple[str, int, ET.Element, str]] = []
        for idx, p in enumerate(paragraphs, 1):
            ppr = p.find("w:pPr", NS)
            sect = ppr.find("w:sectPr", NS) if ppr is not None else None
            if sect is not None:
                sects.append(("paragraph", idx, sect, text_of(p).strip()[:80]))
        body_sect = body.find("w:sectPr", NS)
        if body_sect is not None:
            sects.append(("body", len(paragraphs) + 1, body_sect, "[body end]"))

        relmap: dict[str, tuple[str, str]] = {}
        if rels is not None:
            for rel in rels.findall("rel:Relationship", NS):
                rid = rel.get("Id")
                target = rel.get("Target", "")
                typ = rel.get("Type", "").split("/")[-1]
                if rid:
                    relmap[rid] = (typ, target)

        for sidx, (kind, pidx, sect, text) in enumerate(sects, 1):
            pg_sz = sect.find("w:pgSz", NS)
            pg_mar = sect.find("w:pgMar", NS)
            pg_num = sect.find("w:pgNumType", NS)
            header_refs = []
            footer_refs = []
            for ref in sect.findall("w:headerReference", NS):
                rid = ref.get(q("r:id"))
                header_refs.append((ref.get(q("w:type")), rid, relmap.get(rid or "", ("", ""))[1]))
            for ref in sect.findall("w:footerReference", NS):
                rid = ref.get(q("r:id"))
                footer_refs.append((ref.get(q("w:type")), rid, relmap.get(rid or "", ("", ""))[1]))
            size = ""
            if pg_sz is not None:
                size = f"{twips_to_cm(pg_sz.get(q('w:w')))}x{twips_to_cm(pg_sz.get(q('w:h')))}cm"
            margins = attrs(pg_mar)
            print(
                f"section {sidx}: source={kind} p={pidx} size={size} "
                f"pgNum={attrs(pg_num)} headers={header_refs} footers={footer_refs} endText={text}"
            )
            if margins:
                print(
                    "  margins_cm="
                    f"top:{twips_to_cm(margins.get('top'))} "
                    f"right:{twips_to_cm(margins.get('right'))} "
                    f"bottom:{twips_to_cm(margins.get('bottom'))} "
                    f"left:{twips_to_cm(margins.get('left'))}"
                )

        if bad_outline:
            print("\nWARNINGS: suspicious outline levels")
            for idx, style, outline, ilvl, num_id, text in bad_outline[:80]:
                print(f"p{idx}: style={style} outline={outline} ilvl={ilvl} numId={num_id} text={text}")

        if settings is not None:
            update_fields = settings.find("w:updateFields", NS)
            print(f"\nupdateFields={attrs(update_fields)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
