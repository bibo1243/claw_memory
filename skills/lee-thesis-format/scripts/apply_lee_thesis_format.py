#!/usr/bin/env python3
"""Apply Lee thesis Word format to another DOCX.

The script edits OOXML directly:
- chapter/section headings become real Word numbering (`w:numPr`)
- outline levels follow Lee's thesis rule
- main TOC is changed to levels 1-2
- chapter/reference/appendix sections get their own headers and page numbering

It creates a new DOCX and does not overwrite the source.
"""

from __future__ import annotations

import copy
import re
import shutil
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import xml.etree.ElementTree as ET
from lxml import etree as LET


NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "ct": "http://schemas.openxmlformats.org/package/2006/content-types",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "xml": "http://www.w3.org/XML/1998/namespace",
}

for prefix, uri in NS.items():
    if prefix not in {"ct", "rel", "xml"}:
        ET.register_namespace(prefix, uri)


def q(tag: str) -> str:
    prefix, name = tag.split(":")
    return f"{{{NS[prefix]}}}{name}"


def w_el(name: str, attrs: dict[str, str] | None = None) -> ET.Element:
    el = ET.Element(q(f"w:{name}"))
    if attrs:
        for key, value in attrs.items():
            if ":" in key:
                el.set(q(key), value)
            else:
                el.set(key, value)
    return el


PPR_ORDER = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl",
    "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens",
    "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE",
    "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind",
    "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
    "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
    "sectPr",
]
PPR_RANK = {name: idx for idx, name in enumerate(PPR_ORDER)}

RPR_ORDER = [
    "rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike",
    "dstrike", "outline", "shadow", "emboss", "imprint", "noProof", "snapToGrid",
    "vanish", "webHidden", "color", "spacing", "w", "kern", "position", "sz",
    "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText", "vertAlign",
    "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath",
]
RPR_RANK = {name: idx for idx, name in enumerate(RPR_ORDER)}

LVL_ORDER = [
    "start", "numFmt", "lvlRestart", "pStyle", "isLgl", "suff", "lvlText",
    "lvlPicBulletId", "legacy", "lvlJc", "pPr", "rPr",
]
LVL_RANK = {name: idx for idx, name in enumerate(LVL_ORDER)}


def local_name(tag: str) -> str:
    return tag.split("}")[-1]


def normalize_ppr_order(root: ET.Element) -> None:
    """Word is stricter than LibreOffice about w:pPr child order."""
    normalize_child_order(root, "pPr", PPR_RANK)


def normalize_rpr_order(root: ET.Element) -> None:
    normalize_child_order(root, "rPr", RPR_RANK)


def normalize_lvl_order(root: ET.Element) -> None:
    normalize_child_order(root, "lvl", LVL_RANK)


def normalize_child_order(root: ET.Element, child_name: str, rank: dict[str, int]) -> None:
    for ppr in root.iter(q(f"w:{child_name}")):
        children = list(ppr)
        if len(children) < 2:
            continue
        indexed = list(enumerate(children))
        indexed.sort(key=lambda item: (rank.get(local_name(item[1].tag), 999), item[0]))
        if [child for _, child in indexed] == children:
            continue
        for child in children:
            ppr.remove(child)
        for _, child in indexed:
            ppr.append(child)


def declared_prefixes(root: ET.Element) -> set[str]:
    xml = ET.tostring(root, encoding="unicode")
    head = xml.split(">", 1)[0]
    prefixes = set(re.findall(r'\sxmlns:([A-Za-z0-9_]+)=', head))
    if "xmlns=" in head:
        prefixes.add("")
    return prefixes


def sanitize_mc_ignorable(root: ET.Element) -> None:
    ignorable = root.get(q("mc:Ignorable"))
    if not ignorable:
        return
    prefixes = declared_prefixes(root)
    kept: list[str] = []
    for prefix in ignorable.split():
        if prefix in prefixes and prefix not in kept:
            kept.append(prefix)
    if kept:
        root.set(q("mc:Ignorable"), " ".join(kept))
    else:
        root.attrib.pop(q("mc:Ignorable"), None)


def val(el: ET.Element | None, attr: str = "w:val") -> str | None:
    if el is None:
        return None
    return el.get(q(attr))


def text_of(p: ET.Element) -> str:
    parts: list[str] = []
    for node in p.iter():
        if node.tag == q("w:t") and node.text:
            parts.append(node.text)
        elif node.tag == q("w:tab"):
            parts.append("\t")
        elif node.tag == q("w:br"):
            parts.append("\n")
    return "".join(parts)


def text_only(p: ET.Element) -> str:
    return "".join(node.text or "" for node in p.iter(q("w:t")))


def instr_of(p: ET.Element) -> str:
    return "".join(node.text or "" for node in p.iter(q("w:instrText")))


def ensure_ppr(p: ET.Element) -> ET.Element:
    ppr = p.find("w:pPr", NS)
    if ppr is None:
        ppr = w_el("pPr")
        p.insert(0, ppr)
    return ppr


def remove_children(parent: ET.Element, names: set[str]) -> None:
    for child in list(parent):
        if child.tag in names:
            parent.remove(child)


def set_single(parent: ET.Element, child: ET.Element) -> None:
    remove_children(parent, {child.tag})
    parent.append(child)


def set_pstyle(ppr: ET.Element, style_id: str | None) -> None:
    remove_children(ppr, {q("w:pStyle")})
    if style_id:
        ppr.insert(0, w_el("pStyle", {"w:val": style_id}))


def set_outline(ppr: ET.Element, level: str | None) -> None:
    remove_children(ppr, {q("w:outlineLvl")})
    if level is not None:
        ppr.append(w_el("outlineLvl", {"w:val": level}))


def set_jc(ppr: ET.Element, value: str | None) -> None:
    remove_children(ppr, {q("w:jc")})
    if value:
        ppr.append(w_el("jc", {"w:val": value}))


def set_spacing(ppr: ET.Element, **kwargs: str) -> None:
    remove_children(ppr, {q("w:spacing")})
    ppr.append(w_el("spacing", {f"w:{key}": value for key, value in kwargs.items()}))


def set_indent(ppr: ET.Element, **kwargs: str) -> None:
    remove_children(ppr, {q("w:ind")})
    if kwargs:
        ppr.append(w_el("ind", {f"w:{key}": value for key, value in kwargs.items()}))


def set_num(ppr: ET.Element, num_id: str | None, ilvl: str | None) -> None:
    remove_children(ppr, {q("w:numPr")})
    if num_id is None or ilvl is None:
        return
    num_pr = w_el("numPr")
    num_pr.append(w_el("ilvl", {"w:val": ilvl}))
    num_pr.append(w_el("numId", {"w:val": num_id}))
    ppr.append(num_pr)


def set_ppr_rpr(ppr: ET.Element, *, bold: bool | None = None, size: str = "28") -> None:
    remove_children(ppr, {q("w:rPr")})
    rpr = w_el("rPr")
    rpr.append(w_el("rFonts", {
        "w:ascii": "Times New Roman",
        "w:eastAsia": "標楷體",
        "w:hAnsi": "Times New Roman",
        "w:cs": "Times New Roman",
    }))
    rpr.append(w_el("sz", {"w:val": size}))
    rpr.append(w_el("szCs", {"w:val": size}))
    if bold is True:
        rpr.append(w_el("b"))
        rpr.append(w_el("bCs"))
    ppr.append(rpr)


def normalize_run_rpr(run: ET.Element, *, bold: bool | None = None, size: str = "28") -> None:
    rpr = run.find("w:rPr", NS)
    if rpr is None:
        rpr = w_el("rPr")
        run.insert(0, rpr)
    remove_children(rpr, {q("w:rFonts"), q("w:sz"), q("w:szCs")})
    rpr.insert(0, w_el("rFonts", {
        "w:ascii": "Times New Roman",
        "w:eastAsia": "標楷體",
        "w:hAnsi": "Times New Roman",
        "w:cs": "Times New Roman",
        "w:hint": "eastAsia",
    }))
    rpr.append(w_el("sz", {"w:val": size}))
    rpr.append(w_el("szCs", {"w:val": size}))
    if bold is True:
        if rpr.find("w:b", NS) is None:
            rpr.append(w_el("b"))
        if rpr.find("w:bCs", NS) is None:
            rpr.append(w_el("bCs"))
    elif bold is False:
        remove_children(rpr, {q("w:b"), q("w:bCs")})


def replace_text(p: ET.Element, text: str, *, bold: bool = False, size: str = "28") -> None:
    ppr = p.find("w:pPr", NS)
    preserved = [ppr] if ppr is not None else []
    for child in list(p):
        p.remove(child)
    for child in preserved:
        p.append(child)
    run = w_el("r")
    rpr = w_el("rPr")
    rpr.append(w_el("rFonts", {
        "w:ascii": "Times New Roman",
        "w:eastAsia": "標楷體",
        "w:hAnsi": "Times New Roman",
        "w:cs": "Times New Roman",
        "w:hint": "eastAsia",
    }))
    rpr.append(w_el("sz", {"w:val": size}))
    rpr.append(w_el("szCs", {"w:val": size}))
    if bold:
        rpr.append(w_el("b"))
        rpr.append(w_el("bCs"))
    run.append(rpr)
    t = w_el("t")
    if text.startswith(" ") or text.endswith(" "):
        t.set(q("xml:space"), "preserve")
    t.text = text
    run.append(t)
    p.append(run)


def make_field_paragraph(p: ET.Element, instr: str, placeholder: str = "") -> None:
    ppr = ensure_ppr(p)
    sect = ppr.find("w:sectPr", NS)
    saved_sect = copy.deepcopy(sect) if sect is not None else None
    for child in list(p):
        p.remove(child)
    p.append(ppr)
    remove_children(ppr, {q("w:sectPr")})
    set_outline(ppr, "8")
    set_jc(ppr, None)
    set_indent(ppr)
    set_spacing(ppr, line="360", lineRule="auto")
    set_ppr_rpr(ppr, bold=False, size="28")
    if saved_sect is not None:
        ppr.append(saved_sect)

    def field_run(child: ET.Element) -> ET.Element:
        r = w_el("r")
        r.append(child)
        return r

    p.append(field_run(w_el("fldChar", {"w:fldCharType": "begin"})))
    instr_run = w_el("r")
    instr_text = w_el("instrText")
    instr_text.set(q("xml:space"), "preserve")
    instr_text.text = instr
    instr_run.append(instr_text)
    p.append(instr_run)
    p.append(field_run(w_el("fldChar", {"w:fldCharType": "separate"})))
    if placeholder:
        r = w_el("r")
        normalize_run_rpr(r, bold=False)
        t = w_el("t")
        t.text = placeholder
        r.append(t)
        p.append(r)
    p.append(field_run(w_el("fldChar", {"w:fldCharType": "end"})))


def add_numbering(numbering: ET.Element) -> str:
    abs_ids = [int(el.get(q("w:abstractNumId"))) for el in numbering.findall("w:abstractNum", NS) if (el.get(q("w:abstractNumId")) or "").isdigit()]
    num_ids = [int(el.get(q("w:numId"))) for el in numbering.findall("w:num", NS) if (el.get(q("w:numId")) or "").isdigit()]
    abs_id = str(max(abs_ids, default=0) + 1)
    num_id = str(max(num_ids, default=0) + 1)
    abstract = w_el("abstractNum", {"w:abstractNumId": abs_id})
    abstract.append(w_el("nsid", {"w:val": "6C4B4E45"}))
    abstract.append(w_el("multiLevelType", {"w:val": "hybridMultilevel"}))
    abstract.append(w_el("tmpl", {"w:val": "LEE202606"}))

    levels = [
        ("0", "taiwaneseCountingThousand", "第%1章", {"left": "340", "firstLine": "170"}),
        ("1", "taiwaneseCountingThousand", "第%2節", {"left": "907", "hanging": "907"}),
        ("2", "ideographLegalTraditional", "%3、", {"left": "737", "hanging": "567"}),
        ("3", "taiwaneseCountingThousand", "%4、", {"left": "1247", "hanging": "623"}),
        ("4", "taiwaneseCountingThousand", "（%5）", {"left": "2211", "hanging": "907"}),
        ("5", "decimal", "%6.", {"left": "3452", "hanging": "1134"}),
        ("6", "decimal", "（%7）", {"left": "4331", "hanging": "1588"}),
        ("7", "lowerLetter", "%8.", {"left": "4785", "hanging": "1617"}),
        ("8", "decimal", "%1.%2.%3.%4.%5.%6.%7.%8.%9", {"left": "5294", "hanging": "1700"}),
    ]
    for ilvl, fmt, text, ind in levels:
        lvl = w_el("lvl", {"w:ilvl": ilvl})
        lvl.append(w_el("start", {"w:val": "1"}))
        if ilvl not in {"0"}:
            lvl.append(w_el("lvlRestart", {"w:val": "1"}))
        if ilvl != "8":
            lvl.append(w_el("suff", {"w:val": "nothing"}))
        lvl.append(w_el("lvlText", {"w:val": text}))
        ppr = w_el("pPr")
        ppr.append(w_el("ind", {f"w:{k}": v for k, v in ind.items()}))
        lvl.append(ppr)
        abstract.append(lvl)
    numbering.append(abstract)

    num = w_el("num", {"w:numId": num_id})
    num.append(w_el("abstractNumId", {"w:val": abs_id}))
    numbering.append(num)
    return num_id


def make_header_xml(text: str) -> bytes:
    hdr = ET.Element(q("w:hdr"))
    p = w_el("p")
    ppr = w_el("pPr")
    ppr.append(w_el("pStyle", {"w:val": "ac"}))
    p.append(ppr)
    r = w_el("r")
    rpr = w_el("rPr")
    rpr.append(w_el("rFonts", {"w:ascii": "標楷體", "w:eastAsia": "標楷體", "w:hAnsi": "標楷體"}))
    r.append(rpr)
    t = w_el("t")
    t.text = text
    r.append(t)
    p.append(r)
    hdr.append(p)
    return ET.tostring(hdr, encoding="utf-8", xml_declaration=True)


def make_footer_xml() -> bytes:
    ftr = ET.Element(q("w:ftr"))
    p = w_el("p")
    ppr = w_el("pPr")
    ppr.append(w_el("pStyle", {"w:val": "aa"}))
    p.append(ppr)
    for child in [
        w_el("fldChar", {"w:fldCharType": "begin"}),
        w_el("instrText"),
        w_el("fldChar", {"w:fldCharType": "separate"}),
        w_el("fldChar", {"w:fldCharType": "end"}),
    ]:
        r = w_el("r")
        if child.tag == q("w:instrText"):
            child.set(q("xml:space"), "preserve")
            child.text = " PAGE "
        r.append(child)
        p.append(r)
    ftr.append(p)
    return ET.tostring(ftr, encoding="utf-8", xml_declaration=True)


def next_part_number(names: set[str], prefix: str) -> int:
    nums = []
    pattern = re.compile(rf"word/{prefix}(\d+)\.xml$")
    for name in names:
        m = pattern.match(name)
        if m:
            nums.append(int(m.group(1)))
    return max(nums, default=0) + 1


def next_rid(rels: ET.Element) -> str:
    nums = []
    for rel in rels.findall("rel:Relationship", NS):
        rid = rel.get("Id", "")
        if rid.startswith("rId") and rid[3:].isdigit():
            nums.append(int(rid[3:]))
    return f"rId{max(nums, default=0) + 1}"


def add_relationship(rels: ET.Element, rel_type: str, target: str) -> str:
    rid = next_rid(rels)
    rel = ET.Element(f"{{{NS['rel']}}}Relationship")
    rel.set("Id", rid)
    rel.set("Type", f"http://schemas.openxmlformats.org/officeDocument/2006/relationships/{rel_type}")
    rel.set("Target", target)
    rels.append(rel)
    return rid


def add_content_override(content_types: ET.Element, part_name: str, content_type: str) -> None:
    for override in content_types.findall("ct:Override", NS):
        if override.get("PartName") == part_name:
            return
    override = ET.Element(f"{{{NS['ct']}}}Override")
    override.set("PartName", part_name)
    override.set("ContentType", content_type)
    content_types.append(override)


def serialize_default_ns(root: ET.Element, namespace: str, root_name: str) -> bytes:
    new_root = LET.Element(f"{{{namespace}}}{root_name}", nsmap={None: namespace})
    for child in root:
        local_name = child.tag.split("}")[-1]
        new_child = LET.SubElement(new_root, f"{{{namespace}}}{local_name}")
        for key, value in child.attrib.items():
            new_child.set(key.split("}")[-1], value)
    return LET.tostring(new_root, xml_declaration=True, encoding="UTF-8", standalone=True)


def build_sect_pr(header_rid: str | None, footer_rid: str | None, pg_num: dict[str, str] | None = None) -> ET.Element:
    sect = w_el("sectPr")
    if header_rid:
        sect.append(w_el("headerReference", {"w:type": "default", "r:id": header_rid}))
    if footer_rid:
        sect.append(w_el("footerReference", {"w:type": "default", "r:id": footer_rid}))
    sect.append(w_el("pgSz", {"w:w": "11900", "w:h": "16840"}))
    sect.append(w_el("pgMar", {
        "w:top": "1701",
        "w:right": "1418",
        "w:bottom": "1418",
        "w:left": "1418",
        "w:header": "851",
        "w:footer": "992",
        "w:gutter": "0",
    }))
    if pg_num:
        sect.append(w_el("pgNumType", {f"w:{k}": v for k, v in pg_num.items()}))
    sect.append(w_el("cols", {"w:space": "425"}))
    return sect


def set_section_at(paragraphs: list[ET.Element], para_index_1based: int, sect: ET.Element) -> None:
    p = paragraphs[para_index_1based - 1]
    ppr = ensure_ppr(p)
    remove_children(ppr, {q("w:sectPr")})
    ppr.append(sect)


def clear_paragraph_sections(paragraphs: list[ET.Element], *, preserve_until: int = 0) -> None:
    for idx, p in enumerate(paragraphs, 1):
        if idx <= preserve_until:
            continue
        ppr = p.find("w:pPr", NS)
        if ppr is not None:
            remove_children(ppr, {q("w:sectPr")})


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: apply_lee_thesis_format.py input.docx template.docx output.docx", file=sys.stderr)
        return 2

    input_path = Path(sys.argv[1]).expanduser()
    template_path = Path(sys.argv[2]).expanduser()
    output_path = Path(sys.argv[3]).expanduser()
    if not input_path.exists():
        print(f"Input not found: {input_path}", file=sys.stderr)
        return 2
    if not template_path.exists():
        print(f"Template not found: {template_path}", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "work.docx"
        shutil.copy2(input_path, tmp)
        with ZipFile(tmp, "r") as zin:
            package = {name: zin.read(name) for name in zin.namelist()}

    document = ET.fromstring(package["word/document.xml"])
    document.set(q("mc:Ignorable"), "w14")
    sanitize_mc_ignorable(document)
    rels = ET.fromstring(package["word/_rels/document.xml.rels"])
    content_types = ET.fromstring(package["[Content_Types].xml"])
    settings = ET.fromstring(package["word/settings.xml"])
    sanitize_mc_ignorable(settings)
    numbering = ET.fromstring(package["word/numbering.xml"]) if "word/numbering.xml" in package else ET.Element(q("w:numbering"))
    sanitize_mc_ignorable(numbering)
    num_id = add_numbering(numbering)

    body = document.find("w:body", NS)
    if body is None:
        raise RuntimeError("Invalid DOCX: missing word/body")
    paragraphs = body.findall("w:p", NS)

    front_level0 = {"中文摘要", "Abstract", "謝　　誌", "謝   誌", "謝誌", "目錄", "表目錄", "圖目錄", "參考文獻", "附錄"}
    chapter_titles: dict[int, str] = {}
    special_titles: dict[int, str] = {}

    for idx, p in enumerate(paragraphs, 1):
        raw_text = text_only(p).strip()
        visible_text = text_of(p).strip()
        ppr = ensure_ppr(p)
        remove_children(ppr, {q("w:pageBreakBefore")})

        if 'TOC \\o "1-3"' in instr_of(p) or "預留頁碼" in raw_text:
            replace_text(p, "", bold=False)
            set_outline(ensure_ppr(p), None)
            continue

        if idx == 51:
            make_field_paragraph(p, 'TOC \\o "1-2" \\h \\z \\u', "請更新目錄")
            continue
        if idx == 54:
            make_field_paragraph(p, 'TOC \\h \\z \\c "表"', "請更新表目錄")
            continue
        if idx == 57:
            make_field_paragraph(p, 'TOC \\h \\z \\c "圖"', "請更新圖目錄")
            continue

        chap = re.match(r"^第[一二三四五六七八九十百0-9]+章\s*(.+)$", raw_text)
        sec = re.match(r"^第[一二三四五六七八九十百0-9]+節\s*(.+)$", raw_text)
        cn = re.match(r"^([一二三四五六七八九十]+)[、.]\s*(.+)$", raw_text)
        paren_cn = re.match(r"^[（(]([一二三四五六七八九十]+)[）)]\s*(.+)$", raw_text)
        dec = re.match(r"^(\d+)[.、]\s*(.+)$", raw_text)
        paren_dec = re.match(r"^[（(](\d+)[）)]\s*(.+)$", raw_text)

        if raw_text in front_level0:
            set_pstyle(ppr, None)
            set_outline(ppr, "0")
            set_num(ppr, None, None)
            set_jc(ppr, "center")
            set_indent(ppr)
            set_spacing(ppr, before="240", after="240", line="360", lineRule="auto")
            set_ppr_rpr(ppr, bold=raw_text in {"目錄", "表目錄", "圖目錄", "參考文獻"}, size="28" if raw_text not in {"中文摘要"} else "32")
            for run in p.findall("w:r", NS):
                normalize_run_rpr(run, bold=raw_text in {"目錄", "表目錄", "圖目錄", "參考文獻"} or raw_text == "Abstract", size="28" if raw_text != "中文摘要" else "32")
            if raw_text in {"參考文獻", "附錄"}:
                special_titles[idx] = raw_text
        elif chap:
            title = chap.group(1).strip()
            chapter_titles[idx] = title
            set_pstyle(ppr, "a9")
            set_outline(ppr, "0")
            set_num(ppr, num_id, "0")
            set_jc(ppr, "center")
            set_indent(ppr, leftChars="0")
            set_spacing(ppr, line="360", lineRule="auto")
            set_ppr_rpr(ppr, bold=True)
            replace_text(p, f" {title}", bold=True)
        elif sec:
            title = sec.group(1).strip()
            set_pstyle(ppr, "a9")
            set_outline(ppr, "1")
            set_num(ppr, num_id, "1")
            set_jc(ppr, "center")
            set_indent(ppr, leftChars="0")
            set_spacing(ppr, line="360", lineRule="auto")
            set_ppr_rpr(ppr, bold=True)
            replace_text(p, f" {title}", bold=True)
        elif raw_text.startswith("附錄一 "):
            set_pstyle(ppr, None)
            set_outline(ppr, "1")
            set_num(ppr, None, None)
            set_jc(ppr, "center")
            set_indent(ppr)
            set_spacing(ppr, before="120", after="120", line="360", lineRule="auto")
            set_ppr_rpr(ppr, bold=True)
            for run in p.findall("w:r", NS):
                normalize_run_rpr(run, bold=True)
        elif cn and not raw_text.startswith("一、 訪談說明") and idx < 323:
            title = cn.group(2).strip()
            set_pstyle(ppr, "a9")
            set_outline(ppr, "8")
            set_num(ppr, num_id, "2")
            set_jc(ppr, None)
            set_indent(ppr, leftChars="0", left="737", hanging="567")
            set_spacing(ppr, line="360", lineRule="auto")
            set_ppr_rpr(ppr, bold=True)
            replace_text(p, title, bold=True)
        elif paren_cn and idx < 323:
            title = paren_cn.group(2).strip()
            set_pstyle(ppr, "a9")
            set_outline(ppr, "8")
            set_num(ppr, num_id, "4")
            set_jc(ppr, None)
            set_indent(ppr, leftChars="0", left="2211", hanging="907")
            set_spacing(ppr, line="360", lineRule="auto")
            set_ppr_rpr(ppr, bold=False)
            replace_text(p, title, bold=False)
        elif dec:
            title = dec.group(2).strip()
            set_pstyle(ppr, "a9")
            set_outline(ppr, "8")
            set_num(ppr, num_id, "5")
            set_jc(ppr, None)
            set_indent(ppr, left="3452", hanging="1134")
            set_spacing(ppr, line="360", lineRule="auto")
            set_ppr_rpr(ppr, bold=False)
            replace_text(p, title, bold=False)
        elif paren_dec:
            title = paren_dec.group(2).strip()
            set_pstyle(ppr, "a9")
            set_outline(ppr, "8")
            set_num(ppr, num_id, "6")
            set_jc(ppr, None)
            set_indent(ppr, left="4331", hanging="1588")
            set_spacing(ppr, line="360", lineRule="auto")
            set_ppr_rpr(ppr, bold=False)
            replace_text(p, title, bold=False)
        elif visible_text:
            set_outline(ppr, "8")
            set_num(ppr, None, None)
            set_jc(ppr, "both")
            if idx > 22:
                set_indent(ppr, firstLineChars="200", firstLine="560")
                set_spacing(ppr, line="360", lineRule="auto")
            set_ppr_rpr(ppr, bold=None)
            for run in p.findall("w:r", NS):
                normalize_run_rpr(run, bold=None)
        else:
            set_outline(ppr, None)

    # Add reusable footer for Arabic page numbers if needed.
    package_names = set(package)
    footer_no = next_part_number(package_names, "footer")
    footer_name = f"word/footer{footer_no}.xml"
    package[footer_name] = make_footer_xml()
    footer_rid = add_relationship(rels, "footer", f"footer{footer_no}.xml")
    add_content_override(content_types, f"/{footer_name}", "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml")

    # Add section headers for body parts.
    header_rids: dict[str, str] = {}
    header_text_by_key = {
        "chapter1": "第一章  緒論",
        "chapter2": "第二章  文獻探討",
        "chapter3": "第三章  研究計畫與方法",
        "refs": "參考文獻",
        "appendix": "附錄",
    }
    header_no = next_part_number(package_names | {footer_name}, "header")
    for key, header_text in header_text_by_key.items():
        header_name = f"word/header{header_no}.xml"
        package[header_name] = make_header_xml(header_text)
        header_rids[key] = add_relationship(rels, "header", f"header{header_no}.xml")
        add_content_override(content_types, f"/{header_name}", "application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml")
        header_no += 1

    # `sectPr` belongs to the section ending at that paragraph, so each section
    # break must be on the paragraph before the next visible section title.
    clear_paragraph_sections(paragraphs, preserve_until=22)
    ordered_chapters = sorted(chapter_titles)
    refs_idx = next((idx for idx, title in sorted(special_titles.items()) if title == "參考文獻"), None)
    appendix_idx = next((idx for idx, title in sorted(special_titles.items()) if title == "附錄"), None)

    def boundary_before(idx: int | None) -> int | None:
        if idx is None or idx <= 1:
            return None
        return idx - 1

    if ordered_chapters:
        boundary = boundary_before(ordered_chapters[0])
        if boundary:
            set_section_at(paragraphs, boundary, build_sect_pr(None, footer_rid, {"fmt": "upperRoman", "start": "3"}))
    if len(ordered_chapters) >= 2:
        boundary = boundary_before(ordered_chapters[1])
        if boundary:
            set_section_at(paragraphs, boundary, build_sect_pr(header_rids["chapter1"], footer_rid, {"start": "1"}))
    if len(ordered_chapters) >= 3:
        boundary = boundary_before(ordered_chapters[2])
        if boundary:
            set_section_at(paragraphs, boundary, build_sect_pr(header_rids["chapter2"], footer_rid))
    if refs_idx:
        boundary = boundary_before(refs_idx)
        if boundary:
            set_section_at(paragraphs, boundary, build_sect_pr(header_rids["chapter3"], footer_rid))
    if appendix_idx:
        boundary = boundary_before(appendix_idx)
        if boundary:
            set_section_at(paragraphs, boundary, build_sect_pr(header_rids["refs"], footer_rid))

    body_sect = body.find("w:sectPr", NS)
    if body_sect is not None:
        body.remove(body_sect)
    body.append(build_sect_pr(header_rids["appendix"], footer_rid))

    # Ask Word/LibreOffice to update fields when opened.
    remove_children(settings, {q("w:updateFields")})
    settings.append(w_el("updateFields", {"w:val": "true"}))

    normalize_ppr_order(document)
    normalize_rpr_order(document)
    normalize_ppr_order(numbering)
    normalize_rpr_order(numbering)
    normalize_lvl_order(numbering)
    sanitize_mc_ignorable(document)
    sanitize_mc_ignorable(settings)
    sanitize_mc_ignorable(numbering)
    package["word/document.xml"] = ET.tostring(document, encoding="utf-8", xml_declaration=True)
    package["word/_rels/document.xml.rels"] = serialize_default_ns(rels, NS["rel"], "Relationships")
    package["[Content_Types].xml"] = serialize_default_ns(content_types, NS["ct"], "Types")
    package["word/settings.xml"] = ET.tostring(settings, encoding="utf-8", xml_declaration=True)
    package["word/numbering.xml"] = ET.tostring(numbering, encoding="utf-8", xml_declaration=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output_path, "w", ZIP_DEFLATED) as zout:
        for name, data in package.items():
            zout.writestr(name, data)

    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
