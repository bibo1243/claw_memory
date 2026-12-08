#!/usr/bin/env python3
"""Refresh visible TOC results in a DOCX using a rendered PDF as page evidence.

The DOCX keeps real Word TOC fields. This script only fills the current field
results so the file is readable before Microsoft Word performs a full update.
"""

from __future__ import annotations

import re
import copy
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import xml.etree.ElementTree as ET


NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "xml": "http://www.w3.org/XML/1998/namespace",
}

for prefix, uri in NS.items():
    if prefix != "xml":
        ET.register_namespace(prefix, uri)


def q(tag: str) -> str:
    prefix, name = tag.split(":")
    return f"{{{NS[prefix]}}}{name}"


def w_el(name: str, attrs: dict[str, str] | None = None) -> ET.Element:
    el = ET.Element(q(f"w:{name}"))
    if attrs:
        for key, value in attrs.items():
            el.set(q(key) if ":" in key else key, value)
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


def local_name(tag: str) -> str:
    return tag.split("}")[-1]


def normalize_ppr_order(root: ET.Element) -> None:
    """Word is stricter than LibreOffice about w:pPr child order."""
    normalize_child_order(root, "pPr", PPR_RANK)


def normalize_rpr_order(root: ET.Element) -> None:
    normalize_child_order(root, "rPr", RPR_RANK)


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


def val(el: ET.Element | None) -> str | None:
    return None if el is None else el.get(q("w:val"))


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


def normalized(text: str) -> str:
    return re.sub(r"[\s\u3000]+", "", text)


def instr_of(p: ET.Element) -> str:
    return "".join(node.text or "" for node in p.iter(q("w:instrText")))


def ppr_of(p: ET.Element) -> ET.Element | None:
    return p.find("w:pPr", NS)


def ensure_ppr(p: ET.Element) -> ET.Element:
    ppr = ppr_of(p)
    if ppr is None:
        ppr = w_el("pPr")
        p.insert(0, ppr)
    return ppr


def outline_of(p: ET.Element) -> str | None:
    ppr = ppr_of(p)
    return val(ppr.find("w:outlineLvl", NS)) if ppr is not None else None


def num_ilvl_of(p: ET.Element) -> str | None:
    ppr = ppr_of(p)
    if ppr is None:
        return None
    num_pr = ppr.find("w:numPr", NS)
    if num_pr is None:
        return None
    return val(num_pr.find("w:ilvl", NS))


def pstyle_of(p: ET.Element) -> str | None:
    ppr = ppr_of(p)
    return val(ppr.find("w:pStyle", NS)) if ppr is not None else None


def chinese_number(n: int) -> str:
    digits = "零一二三四五六七八九"
    if n <= 10:
        return "十" if n == 10 else digits[n]
    if n < 20:
        return "十" + digits[n % 10]
    if n < 100:
        tens, ones = divmod(n, 10)
        return digits[tens] + "十" + (digits[ones] if ones else "")
    return str(n)


def chinese_to_int(text: str) -> int | None:
    values = {c: i for i, c in enumerate("零一二三四五六七八九")}
    if text == "十":
        return 10
    if text.startswith("十") and len(text) == 2:
        return 10 + values.get(text[1], 0)
    if "十" in text:
        left, right = text.split("十", 1)
        if left in values:
            return values[left] * 10 + (values.get(right, 0) if right else 0)
    if text in values:
        return values[text]
    return int(text) if text.isdigit() else None


def label_needles(label: str) -> list[str]:
    needles = [normalized(label)]
    m = re.match(r"^第([一二三四五六七八九十百0-9]+)([章節])(.+)$", label)
    if m:
        number = chinese_to_int(m.group(1))
        if number is not None:
            alt = f"第{number}{m.group(2)}{m.group(3)}"
            needles.append(normalized(alt))
    return list(dict.fromkeys(needles))


def is_front_matter_label(label: str) -> bool:
    key = normalized(label)
    return key in {"中文摘要", "Abstract", "謝誌", "目錄", "表目錄", "圖目錄"}


def is_roman_page(page_text: str) -> bool:
    return bool(re.fullmatch(r"[IVXLCDM]+", page_text.strip()))


def extract_pdf_pages(pdf_path: Path) -> list[tuple[str, str]]:
    pdftotext = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"
    if not Path(pdftotext).exists():
        raise RuntimeError("pdftotext not found; install poppler or pass a PDF produced by a toolchain with pdftotext available")
    text = subprocess.check_output([pdftotext, "-layout", str(pdf_path), "-"], text=True)
    raw_pages = text.split("\f")
    if raw_pages and not raw_pages[-1].strip():
        raw_pages.pop()
    pages: list[tuple[str, str]] = []
    for page in raw_pages:
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        footer = lines[-1] if lines else ""
        pages.append((page, footer))
    return pages


def page_for_label(label: str, pages: list[tuple[str, str]]) -> str:
    needles = label_needles(label)
    prefer_roman = is_front_matter_label(label)
    prefer_centered = bool(re.match(r"^第[一二三四五六七八九十百0-9]+節", label))
    exact_heading_candidates: list[str] = []
    centered_line_candidates: list[str] = []
    line_start_candidates: list[str] = []
    candidates: list[str] = []
    for page_text, footer in pages:
        footer = footer.strip()
        if prefer_roman != is_roman_page(footer):
            continue
        for line in page_text.splitlines():
            line_key = normalized(line)
            if prefer_roman and any(line_key == needle for needle in needles):
                exact_heading_candidates.append(footer)
                break
            if not any(line_key.startswith(needle) for needle in needles):
                continue
            if prefer_centered and re.match(r"^\s{2,}\S", line):
                centered_line_candidates.append(footer)
                break
            if not prefer_centered:
                line_start_candidates.append(footer)
                break
        page_key = normalized(page_text)
        if any(needle in page_key for needle in needles):
            candidates.append(footer)
    if exact_heading_candidates:
        return exact_heading_candidates[0]
    if centered_line_candidates:
        return centered_line_candidates[0]
    if line_start_candidates:
        return line_start_candidates[0]
    if not candidates and prefer_roman:
        for page_text, footer in pages:
            footer = footer.strip()
            for line in page_text.splitlines():
                line_key = normalized(line)
                if any(line_key.startswith(needle) for needle in needles):
                    return footer
            page_key = normalized(page_text)
            if any(needle in page_key for needle in needles):
                candidates.append(footer)
    if not candidates:
        raise RuntimeError(f"Could not locate TOC label in PDF: {label}")
    return candidates[0]


def max_bookmark_id(document: ET.Element) -> int:
    ids = []
    for el in document.iter(q("w:bookmarkStart")):
        bid = el.get(q("w:id"))
        if bid and bid.isdigit():
            ids.append(int(bid))
    return max(ids, default=0)


def add_bookmark(p: ET.Element, name: str, bookmark_id: int) -> None:
    for existing in p.iter(q("w:bookmarkStart")):
        if existing.get(q("w:name")) == name:
            return
    insert_at = 1 if len(p) and p[0].tag == q("w:pPr") else 0
    p.insert(insert_at, w_el("bookmarkStart", {"w:id": str(bookmark_id), "w:name": name}))
    p.append(w_el("bookmarkEnd", {"w:id": str(bookmark_id)}))


def collect_main_toc_entries(document: ET.Element, pages: list[tuple[str, str]]) -> list[dict[str, object]]:
    body = document.find("w:body", NS)
    if body is None:
        raise RuntimeError("Invalid DOCX: missing body")

    entries: list[dict[str, object]] = []
    chapter_no = 0
    section_no = 0
    bookmark_id = max_bookmark_id(document) + 1

    for p in body.findall("w:p", NS):
        text = text_of(p).strip()
        if not text:
            continue
        outline = outline_of(p)
        if outline not in {"0", "1"}:
            continue
        if instr_of(p).strip():
            continue

        ilvl = num_ilvl_of(p)
        level = 1 if outline == "0" else 2
        label = text
        if outline == "0" and ilvl == "0":
            chapter_no += 1
            section_no = 0
            label = f"第{chinese_number(chapter_no)}章 {text.strip()}"
        elif outline == "1" and ilvl == "1":
            section_no += 1
            label = f"第{chinese_number(section_no)}節 {text.strip()}"

        bookmark_name = f"_Toc20260610{len(entries) + 1:04d}"
        add_bookmark(p, bookmark_name, bookmark_id)
        bookmark_id += 1
        entries.append({
            "level": level,
            "label": label,
            "page": page_for_label(label, pages),
            "bookmark": bookmark_name,
            "paragraph": p,
        })

    return entries


def toc_rpr(*, web_hidden: bool = False, hyperlink_style: bool = False) -> ET.Element:
    rpr = w_el("rPr")
    if hyperlink_style:
        rpr.append(w_el("rStyle", {"w:val": "af5"}))
    rpr.append(w_el("rFonts", {
        "w:ascii": "Times New Roman",
        "w:eastAsia": "標楷體",
        "w:hAnsi": "Times New Roman",
        "w:cs": "Times New Roman",
        "w:hint": "eastAsia",
    }))
    rpr.append(w_el("color", {"w:val": "000000"}))
    rpr.append(w_el("noProof"))
    if web_hidden:
        rpr.append(w_el("webHidden"))
    rpr.append(w_el("sz", {"w:val": "28"}))
    rpr.append(w_el("szCs", {"w:val": "28"}))
    return rpr


def text_run(text: str, *, web_hidden: bool = False, hyperlink_style: bool = False) -> ET.Element:
    r = w_el("r")
    r.append(toc_rpr(web_hidden=web_hidden, hyperlink_style=hyperlink_style))
    t = w_el("t")
    if text.startswith(" ") or text.endswith(" "):
        t.set(q("xml:space"), "preserve")
    t.text = text
    r.append(t)
    return r


def tab_run(*, web_hidden: bool = False) -> ET.Element:
    r = w_el("r")
    r.append(toc_rpr(web_hidden=web_hidden))
    r.append(w_el("tab"))
    return r


def field_run(child: ET.Element, *, web_hidden: bool = False) -> ET.Element:
    r = w_el("r")
    r.append(toc_rpr(web_hidden=web_hidden))
    r.append(child)
    return r


def instr_run(instr: str, *, web_hidden: bool = False) -> ET.Element:
    instr_text = w_el("instrText")
    instr_text.set(q("xml:space"), "preserve")
    instr_text.text = instr
    return field_run(instr_text, web_hidden=web_hidden)


def toc_ppr(style_id: str) -> ET.Element:
    ppr = w_el("pPr")
    tabs = w_el("tabs")
    tabs.append(w_el("tab", {"w:val": "right", "w:leader": "dot", "w:pos": "9054"}))
    ppr.append(tabs)
    if style_id == "2":
        ppr.append(w_el("ind", {"w:left": "240"}))
    ppr.append(w_el("spacing", {"w:before": "0", "w:after": "0", "w:line": "300", "w:lineRule": "auto"}))
    rpr = w_el("rPr")
    rpr.append(w_el("rFonts", {
        "w:ascii": "Times New Roman",
        "w:eastAsia": "標楷體",
        "w:hAnsi": "Times New Roman",
        "w:cs": "Times New Roman",
    }))
    rpr.append(w_el("color", {"w:val": "000000"}))
    rpr.append(w_el("noProof"))
    rpr.append(w_el("sz", {"w:val": "28"}))
    rpr.append(w_el("szCs", {"w:val": "28"}))
    ppr.append(rpr)
    return ppr


def build_toc_entry_paragraph(entry: dict[str, object]) -> ET.Element:
    level = int(entry["level"])
    label = str(entry["label"])
    page = str(entry["page"])

    p = w_el("p")
    p.append(toc_ppr("11" if level == 1 else "2"))
    p.append(text_run(label))
    p.append(tab_run())
    p.append(text_run(page))
    return p


def build_empty_toc_field(instr: str) -> ET.Element:
    p = w_el("p")
    ppr = w_el("pPr")
    ppr.append(w_el("spacing", {"w:before": "0", "w:after": "0", "w:line": "1", "w:lineRule": "exact"}))
    ppr.append(w_el("outlineLvl", {"w:val": "8"}))
    p.append(ppr)
    p.append(field_run(w_el("fldChar", {"w:fldCharType": "begin"})))
    p.append(instr_run(f" {instr} "))
    p.append(field_run(w_el("fldChar", {"w:fldCharType": "separate"})))
    p.append(field_run(w_el("fldChar", {"w:fldCharType": "end"})))
    return p


def copy_paragraph_contents(dst: ET.Element, src: ET.Element) -> None:
    dst_ppr = ppr_of(dst)
    saved_sect = None
    if dst_ppr is not None:
        sect = dst_ppr.find("w:sectPr", NS)
        if sect is not None:
            saved_sect = copy.deepcopy(sect)
    for child in list(dst):
        dst.remove(child)
    for child in list(src):
        dst.append(child)
    if saved_sect is not None:
        ppr = ensure_ppr(dst)
        for child in list(ppr):
            if child.tag == q("w:sectPr"):
                ppr.remove(child)
        ppr.append(saved_sect)


def exact_outline_title(p: ET.Element, title: str) -> bool:
    return outline_of(p) == "0" and normalized(text_of(p).strip()) == normalized(title)


def remove_paragraphs_between(body: ET.Element, start_p: ET.Element, stop_title: str | None) -> None:
    children = list(body)
    try:
        start_idx = children.index(start_p)
    except ValueError:
        return
    remove: list[ET.Element] = []
    for child in children[start_idx + 1:]:
        if child.tag != q("w:p"):
            continue
        if stop_title and exact_outline_title(child, stop_title):
            break
        if stop_title is None and outline_of(child) in {"0", "1"} and text_of(child).strip():
            break
        remove.append(child)
    for child in remove:
        body.remove(child)


def replace_toc_field(body: ET.Element, field_p: ET.Element, instr: str, entries: list[dict[str, object]], stop_title: str | None) -> None:
    if not entries:
        copy_paragraph_contents(field_p, build_empty_toc_field(instr))
        return

    remove_paragraphs_between(body, field_p, stop_title)
    children = list(body)
    start_idx = children.index(field_p)
    copy_paragraph_contents(field_p, build_empty_toc_field(instr))
    built = [build_toc_entry_paragraph(entry) for entry in entries]
    for offset, p in enumerate(built, 1):
        body.insert(start_idx + offset, p)


def add_page_break_before_title(body: ET.Element, title: str) -> None:
    for p in body.findall("w:p", NS):
        if not exact_outline_title(p, title):
            continue
        ppr = ensure_ppr(p)
        for child in list(ppr):
            if child.tag == q("w:pageBreakBefore"):
                ppr.remove(child)
        ppr.insert(0, w_el("pageBreakBefore"))
        return
    raise RuntimeError(f"Title not found for page break: {title}")


def find_toc_field_paragraph(body: ET.Element, pattern: str) -> ET.Element:
    for p in body.findall("w:p", NS):
        instr = instr_of(p)
        if pattern in instr:
            return p
    raise RuntimeError(f"TOC field not found: {pattern}")


def remove_obsolete_placeholder_paragraphs(body: ET.Element) -> None:
    for p in list(body.findall("w:p", NS)):
        if 'TOC \\o "1-3"' not in instr_of(p) and "預留頁碼" not in text_of(p):
            continue
        ppr = ppr_of(p)
        if ppr is not None and ppr.find("w:sectPr", NS) is not None:
            continue
        body.remove(p)


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: refresh_visible_toc_from_pdf.py input.docx rendered.pdf output.docx", file=sys.stderr)
        return 2

    input_docx = Path(sys.argv[1]).expanduser()
    pdf_path = Path(sys.argv[2]).expanduser()
    output_docx = Path(sys.argv[3]).expanduser()
    if not input_docx.exists():
        print(f"Input DOCX not found: {input_docx}", file=sys.stderr)
        return 2
    if not pdf_path.exists():
        print(f"Rendered PDF not found: {pdf_path}", file=sys.stderr)
        return 2

    with ZipFile(input_docx, "r") as zin:
        package = {name: zin.read(name) for name in zin.namelist()}

    document = ET.fromstring(package["word/document.xml"])
    sanitize_mc_ignorable(document)
    body = document.find("w:body", NS)
    if body is None:
        raise RuntimeError("Invalid DOCX: missing body")

    remove_obsolete_placeholder_paragraphs(body)
    pages = extract_pdf_pages(pdf_path)
    main_entries = collect_main_toc_entries(document, pages)

    main_field = find_toc_field_paragraph(body, 'TOC \\o "1-2"')
    table_field = find_toc_field_paragraph(body, 'TOC \\h \\z \\c "表"')
    figure_field = find_toc_field_paragraph(body, 'TOC \\h \\z \\c "圖"')

    replace_toc_field(body, main_field, 'TOC \\o "1-2" \\h \\z \\u', main_entries, "表目錄")
    replace_toc_field(body, table_field, 'TOC \\h \\z \\c "表"', [], "圖目錄")
    replace_toc_field(body, figure_field, 'TOC \\h \\z \\c "圖"', [], None)
    add_page_break_before_title(body, "表目錄")
    add_page_break_before_title(body, "圖目錄")

    normalize_ppr_order(document)
    normalize_rpr_order(document)
    sanitize_mc_ignorable(document)
    package["word/document.xml"] = ET.tostring(document, encoding="utf-8", xml_declaration=True)
    if "word/settings.xml" in package:
        settings = ET.fromstring(package["word/settings.xml"])
        for child in list(settings):
            if child.tag == q("w:updateFields"):
                settings.remove(child)
        sanitize_mc_ignorable(settings)
        package["word/settings.xml"] = ET.tostring(settings, encoding="utf-8", xml_declaration=True)
    if "word/numbering.xml" in package:
        numbering = ET.fromstring(package["word/numbering.xml"])
        sanitize_mc_ignorable(numbering)
        package["word/numbering.xml"] = ET.tostring(numbering, encoding="utf-8", xml_declaration=True)
    output_docx.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / output_docx.name
        with ZipFile(tmp, "w", ZIP_DEFLATED) as zout:
            for name, data in package.items():
                zout.writestr(name, data)
        shutil.copy2(tmp, output_docx)

    print(f"main_toc_entries={len(main_entries)}")
    print(output_docx)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
