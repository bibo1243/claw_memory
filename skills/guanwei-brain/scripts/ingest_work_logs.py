#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from docx import Document


ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "references"
DAILY = REF / "daily"
TOPICS = REF / "topics"
WORK_LOG_DIR = Path("/Users/leegary/Library/CloudStorage/OneDrive-TKCY/個人app/個人資料夾/工作日誌")

TOPIC_KEYWORDS = {
    "hr-aurora": ["震旦", "人資", "排班", "簽核", "特休", "打卡", "班表", "班別", "請假", "加班"],
    "line-workflow": ["LINE", "line", "CopyLess", "鍵盤", "擷取", "重撈", "品質閘門", "對話"],
    "work-log-rules": ["工作日誌", "Word", "草稿", "寄", "規則", "技能", "skill", "資料來源", "去重"],
    "admin-operations": ["行政", "庶務", "物資", "白米", "感應扣", "鑰匙", "清潔", "瓦斯", "水蜜桃", "雞蛋", "活動", "浴佛", "文物展", "車"],
    "board-property": ["董事", "董事會", "不動產", "店面", "石門", "林地", "慈益", "博館東街", "租賃", "土地"],
    "care-safety": ["少家", "兒家", "兒少", "少年", "衝突", "驗傷", "風險", "同房", "自學假", "教保", "主管", "安全"],
}

STATUS_ACTIVE_WORDS = ["持續追蹤", "待追蹤", "待後續", "需", "後續", "確認", "關閉", "刪除", "留意", "提董事會"]
DECISION_WORDS = ["確認", "已建立", "已完成", "決議", "原則", "暫時", "不列入", "刪除", "調整", "規則", "提醒", "判斷"]


@dataclass
class Item:
    date: str
    title: str
    content: str
    progress: str
    source: str
    source_file: str
    category: str


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def parse_date(path: Path) -> str:
    match = re.search(r"(20\d{2})[.-](\d{2})[.-](\d{2})", path.name)
    if not match:
        return "unknown-date"
    return "-".join(match.groups())


def is_backup(path: Path) -> bool:
    name = path.name.lower()
    return "backup" in name or "備份" in name or "工作週誌" in path.name or "weekly" in name


def official_docx_files() -> list[Path]:
    files = []
    for path in sorted(WORK_LOG_DIR.glob("*.docx")):
        if is_backup(path):
            continue
        if "工作日誌" not in path.name:
            continue
        files.append(path)
    return files


def extract_items(path: Path) -> list[Item]:
    doc = Document(path)
    if not doc.tables:
        return []
    date = parse_date(path)
    items: list[Item] = []
    category = ""
    for table in doc.tables:
        for row in table.rows[1:]:
            cells = [normalize(cell.text) for cell in row.cells]
            if not any(cells):
                continue
            if len(set(cells)) == 1:
                category = cells[0]
                continue
            title = cells[0]
            content = cells[1] if len(cells) > 1 else ""
            progress_source = cells[2] if len(cells) > 2 else ""
            if not title or title in {"項目", category}:
                continue
            progress = progress_source.split("資料來源：", 1)[0].strip() or "未標示"
            source = ""
            if "資料來源：" in progress_source:
                source = progress_source.split("資料來源：", 1)[1].strip()
            items.append(Item(date, title, content, progress, source, str(path), category))
    return items


def load_exclusions() -> list[dict]:
    path = REF / "exclusions.jsonl"
    if not path.exists():
        return []
    exclusions: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            exclusions.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return exclusions


def is_excluded(item: Item, exclusions: list[dict]) -> bool:
    for rule in exclusions:
        if rule.get("date") and rule["date"] != item.date:
            continue
        title_contains = rule.get("title_contains")
        if title_contains and title_contains not in item.title:
            continue
        content_contains = rule.get("content_contains")
        if content_contains and content_contains not in item.content:
            continue
        return True
    return False


def topic_for(item: Item) -> str:
    text = f"{item.title} {item.content} {item.category}"
    if any(kw in text for kw in ["工作日誌", "寄信", "寄出前", "去重", "最新正式 Word"]):
        return "work-log-rules"
    if item.title.startswith("心得"):
        return "work-log-rules"
    if any(kw in text for kw in ["震旦", "班表", "班別", "特休", "簽核", "打卡", "人資"]):
        return "hr-aurora"
    scores = {
        topic: sum(1 for kw in keywords if kw in text)
        for topic, keywords in TOPIC_KEYWORDS.items()
    }
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "admin-operations"


def status_for(item: Item) -> str:
    text = f"{item.title} {item.content} {item.progress}"
    if any(word in text for word in STATUS_ACTIVE_WORDS) or "持續" in item.progress or "待" in item.progress:
        return "active"
    if "已完成" in item.progress:
        return "done"
    return "reference"


def make_record(item: Item, index: int) -> dict:
    topic = topic_for(item)
    status = status_for(item)
    decision = item.content[:260] + ("..." if len(item.content) > 260 else "")
    follow_up = ""
    if status == "active":
        follow_up = infer_follow_up(item)
    keywords = sorted({kw for kws in TOPIC_KEYWORDS.values() for kw in kws if kw in f"{item.title} {item.content}"})
    return {
        "id": f"{item.date}-{index:03d}-{slugify(item.title)}",
        "date": item.date,
        "topic": topic,
        "type": "decision" if any(w in f"{item.title} {item.content}" for w in DECISION_WORDS) else "work-log-item",
        "title": item.title,
        "decision": decision,
        "reason": item.category,
        "status": status,
        "follow_up": follow_up,
        "source": item.source_file,
        "keywords": keywords,
    }


def infer_follow_up(item: Item) -> str:
    text = item.content
    sentences = re.split(r"(?<=[。；;])\s*", text)
    candidates = [s for s in sentences if any(w in s for w in STATUS_ACTIVE_WORDS)]
    if candidates:
        return normalize(candidates[-1])[:220]
    return normalize(item.progress)


def slugify(text: str) -> str:
    text = re.sub(r"-?20\d{2}[.-]\d{2}[.-]\d{2}.*$", "", text)
    text = re.sub(r"[^\w\u4e00-\u9fff]+", "-", text).strip("-")
    return text[:48] or "item"


def write_daily(items_by_date: dict[str, list[Item]], records_by_date: dict[str, list[dict]]) -> None:
    DAILY.mkdir(parents=True, exist_ok=True)
    for date, items in sorted(items_by_date.items()):
        records = records_by_date.get(date, [])
        lines = [f"# {date} 工作日誌索引", ""]
        lines.append("## 決策與重點")
        for record in records:
            lines.append(f"- **{record['title']}**（{record['topic']}，{record['status']}）")
            lines.append(f"  - {record['decision']}")
            if record.get("follow_up"):
                lines.append(f"  - 下一步：{record['follow_up']}")
        lines.append("")
        lines.append("## 原始日誌項目")
        for item in items:
            lines.append(f"### {item.title}")
            lines.append(f"- 分類：{item.category}")
            lines.append(f"- 進度：{item.progress}")
            if item.source:
                lines.append(f"- 資料來源：{item.source}")
            lines.append(f"- 摘要：{item.content[:500]}{'...' if len(item.content) > 500 else ''}")
            lines.append(f"- 來源檔：{item.source_file}")
            lines.append("")
        (DAILY / f"{date}.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_topics(records: list[dict]) -> None:
    TOPICS.mkdir(parents=True, exist_ok=True)
    for topic in TOPIC_KEYWORDS:
        topic_records = [r for r in records if r["topic"] == topic]
        lines = [f"# {topic}", ""]
        if not topic_records:
            lines.append("目前尚無索引項目。")
        for record in sorted(topic_records, key=lambda r: r["date"], reverse=True):
            lines.append(f"## {record['date']} {record['title']}")
            lines.append(f"- 狀態：{record['status']}")
            lines.append(f"- 決策/脈絡：{record['decision']}")
            if record.get("follow_up"):
                lines.append(f"- 下一步：{record['follow_up']}")
            lines.append(f"- 來源：{record['source']}")
            lines.append("")
        (TOPICS / f"{topic}.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_index(records: list[dict], dates: list[str]) -> None:
    REF.mkdir(parents=True, exist_ok=True)
    active = [r for r in records if r["status"] == "active"]
    lines = [
        "# 冠葦大腦索引",
        "",
        f"更新時間：{datetime.now().isoformat(timespec='seconds')}",
        "",
        "## 使用方式",
        "- 先用 `scripts/query_brain.py 關鍵字` 查決策索引。",
        "- 查到主題後，再讀 `topics/*.md`。",
        "- 需要日期脈絡時，再讀 `daily/YYYY-MM-DD.md`。",
        "",
        "## 日期",
    ]
    for date in sorted(dates, reverse=True):
        lines.append(f"- `daily/{date}.md`")
    lines.extend(["", "## 主題"])
    for topic in TOPIC_KEYWORDS:
        count = sum(1 for r in records if r["topic"] == topic)
        lines.append(f"- `topics/{topic}.md`：{count} 筆")
    lines.extend(["", "## 目前待追蹤"])
    for record in sorted(active, key=lambda r: r["date"], reverse=True):
        lines.append(f"- [{record['date']}] {record['title']}：{record.get('follow_up') or record['decision']}")
    (REF / "index.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")

    follow_lines = ["# 目前待追蹤事項", ""]
    for record in sorted(active, key=lambda r: r["date"], reverse=True):
        follow_lines.append(f"## {record['date']} {record['title']}")
        follow_lines.append(f"- 主題：{record['topic']}")
        follow_lines.append(f"- 下一步：{record.get('follow_up') or record['decision']}")
        follow_lines.append(f"- 來源：{record['source']}")
        follow_lines.append("")
    (REF / "active-followups.md").write_text("\n".join(follow_lines).rstrip() + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest Gary work-log docx files into Guanwei Brain indexes.")
    parser.add_argument("files", nargs="*", help="docx files to ingest; default scans official daily work logs")
    args = parser.parse_args()

    files = [Path(f).expanduser() for f in args.files] if args.files else official_docx_files()
    files = [p for p in files if p.exists() and p.suffix.lower() == ".docx" and not is_backup(p)]
    if not files:
        raise SystemExit("No official work-log docx files found.")

    exclusions = load_exclusions()
    all_items: list[Item] = []
    for path in files:
        for item in extract_items(path):
            if not is_excluded(item, exclusions):
                all_items.append(item)

    items_by_date: dict[str, list[Item]] = {}
    records_by_date: dict[str, list[dict]] = {}
    records: list[dict] = []
    for item in all_items:
        items_by_date.setdefault(item.date, []).append(item)
    for date, items in items_by_date.items():
        day_records = [make_record(item, idx + 1) for idx, item in enumerate(items)]
        records_by_date[date] = day_records
        records.extend(day_records)

    REF.mkdir(parents=True, exist_ok=True)
    (REF / "decision-index.jsonl").write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
        encoding="utf-8",
    )
    write_daily(items_by_date, records_by_date)
    write_topics(records)
    write_index(records, sorted(items_by_date))

    print(json.dumps({
        "files": [str(p) for p in files],
        "items": len(all_items),
        "records": len(records),
        "dates": sorted(items_by_date),
        "references": str(REF),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
