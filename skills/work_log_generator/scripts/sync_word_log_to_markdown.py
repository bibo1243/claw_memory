#!/usr/bin/env python3
"""
Synchronize an existing work-log Word file back to its Markdown draft.

This is intentionally conservative: it reads the formal three-column work-log
table, preserves task/category structure, converts Word outline levels back to
L0-L5 markers, and keeps real hyperlink targets in Markdown attachment lines.
"""

import os
import re
import sys
from docx import Document
from docx.oxml.ns import qn


def paragraph_text_with_links(paragraph):
    parts = []
    rels = paragraph.part.rels
    for child in paragraph._p:
        if child.tag == qn("w:hyperlink"):
            rid = child.get(qn("r:id"))
            text = "".join(child.xpath(".//w:t/text()"))
            url = rels[rid].target_ref if rid in rels else None
            if text and url:
                parts.append(f"[{text}]({url})")
            elif text:
                parts.append(text)
        elif child.tag == qn("w:r"):
            parts.append("".join(child.xpath(".//w:t/text()")))
    return "".join(parts).strip()


def outline_level(paragraph):
    ppr = paragraph._p.find(qn("w:pPr"))
    if ppr is None:
        return None
    numpr = ppr.find(qn("w:numPr"))
    if numpr is None:
        return None
    ilvl = numpr.find(qn("w:ilvl"))
    if ilvl is None:
        return 0
    val = ilvl.get(qn("w:val"))
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def clean_cell_text(cell):
    text = cell.text.strip().replace("\n", " ").strip()

    return text


def load_attachment_link_map(md_path):
    """Load sidecar attachment links if present.

    Expected sidecar filename:
      <date>_工作日誌附件連結.md
    Each bullet line follows:
      - 標題：https://...
    """
    folder = os.path.dirname(md_path)
    basename = os.path.basename(md_path)
    match = re.search(r"(\d{4}-\d{2}-\d{2})", basename)
    if not match:
        return {}

    sidecar = os.path.join(folder, f"{match.group(1)}_工作日誌附件連結.md")
    if not os.path.exists(sidecar):
        return {}

    mapping = {}
    pending_label = None
    with open(sidecar, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            stripped = line.strip()
            if not stripped:
                continue

            # Newer sidecar format:
            # - 檔名
            #   - https://...
            if stripped.startswith("- ") and "：" not in stripped:
                candidate = stripped[2:].strip()
                if candidate.startswith("http"):
                    if pending_label:
                        mapping[pending_label] = candidate
                        pending_label = None
                    continue
                pending_label = candidate
                continue

            # Older single-line format:
            # - 標題：https://...
            if stripped.startswith("- ") and "：" in stripped:
                label, url = stripped[2:].split("：", 1)
                label = label.strip()
                url = url.strip()
                if label and url.startswith("http"):
                    mapping[label] = url
                pending_label = None
                continue

            # Defensive support for accidentally de-bulleted URL line.
            if stripped.startswith("http") and pending_label:
                mapping[pending_label] = stripped
                pending_label = None
    return mapping


def export_word_log_to_markdown(word_path, md_path):
    doc = Document(word_path)
    lines = ["# 工作日誌", ""]
    attachment_link_map = load_attachment_link_map(md_path)

    if not doc.tables:
        raise RuntimeError("Word file does not contain a work-log table")

    table = None
    for candidate in doc.tables:
        if not candidate.rows or len(candidate.rows[0].cells) < 3:
            continue
        first_row = [clean_cell_text(c) for c in candidate.rows[0].cells[:3]]
        if first_row == ["項目", "內容", "進度"]:
            table = candidate
            break

    if table is None:
        raise RuntimeError("Could not locate formal work-log table with 項目/內容/進度 header")

    for row_index, row in enumerate(table.rows):
        cells = row.cells
        if len(cells) < 3:
            continue

        left = clean_cell_text(cells[0])
        middle = clean_cell_text(cells[1])
        right = clean_cell_text(cells[2])

        if row_index == 0 and {"項目", "內容"} & {left, middle}:
            continue
        if not left and not middle and not right:
            continue

        if left and left == middle == right:
            lines.extend([f"## {left}", ""])
            continue

        if left:
            lines.append(f"#### {left}")
            if right:
                lines.append(f"- **進度**：{right}")

            for paragraph in cells[1].paragraphs:
                text = paragraph_text_with_links(paragraph)
                if not text:
                    continue

                if text.startswith("附件："):
                    attachment_text = text.removeprefix("附件：").strip()
                    attachment_parts = []
                    split_parts = re.split(r"[；;]", attachment_text)
                    for raw_part in [part.strip() for part in split_parts if part.strip()]:
                        url = attachment_link_map.get(raw_part)
                        if url:
                            attachment_parts.append(f"[{raw_part}]({url})")
                        else:
                            attachment_parts.append(raw_part)
                    lines.append(f"- **附件**：{'；'.join(attachment_parts)}")
                    continue

                level = outline_level(paragraph)
                if level is None:
                    level = 0
                level = max(0, min(level, 5))
                indent = "  " * level
                lines.append(f"{indent}- L{level}: {text}")

            lines.append("")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")


def main():
    if len(sys.argv) != 3:
        print("Usage: sync_word_log_to_markdown.py <word.docx> <draft.md>")
        sys.exit(1)

    word_path = os.path.expanduser(sys.argv[1])
    md_path = os.path.expanduser(sys.argv[2])

    if not os.path.exists(word_path):
        print(f"Missing Word file: {word_path}")
        sys.exit(1)

    export_word_log_to_markdown(word_path, md_path)
    print(f"Synced Word to Markdown: {md_path}")


if __name__ == "__main__":
    main()
