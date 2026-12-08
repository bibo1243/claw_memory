#!/usr/bin/env python3
"""聊天室增量歷史庫：保留來源、精確重建原文，依時間查詢及不限時數回溯。"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import unicodedata
import uuid
import zlib


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def title_key(value: str) -> str:
    # 人數可變；其餘名稱不做模糊比對，避免相似群名被混併。
    value = unicodedata.normalize("NFKC", value).strip()
    return re.sub(r"\s*\([\d,]+\)\s*$", "", value)


class History:
    def __init__(self, path: Path):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=30)
        self.path.chmod(0o600)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS rooms (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, title_key TEXT NOT NULL,
                identity_status TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS texts (hash TEXT PRIMARY KEY, text TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY, room_id TEXT NOT NULL REFERENCES rooms(id),
                timestamp TEXT NOT NULL, body_hash TEXT NOT NULL REFERENCES texts(hash),
                occurrence INTEGER NOT NULL,
                UNIQUE(room_id,timestamp,body_hash,occurrence));
            CREATE INDEX IF NOT EXISTS room_time ON messages(room_id,timestamp,id);
            CREATE TABLE IF NOT EXISTS captures (
                id TEXT PRIMARY KEY, source TEXT UNIQUE NOT NULL, room_id TEXT NOT NULL REFERENCES rooms(id),
                title TEXT NOT NULL, sha256 TEXT NOT NULL, layout BLOB NOT NULL,
                message_ids TEXT NOT NULL, added INTEGER NOT NULL, duplicated INTEGER NOT NULL,
                identity_status TEXT NOT NULL);
        """)

    def close(self):
        self.db.close()

    def intern(self, text):
        key = digest(text)
        self.db.execute("INSERT OR IGNORE INTO texts VALUES (?,?)", (key, text))
        return key

    def room_for(self, title, messages, explicit=None):
        if explicit:
            row = self.db.execute("SELECT * FROM rooms WHERE id=?", (explicit,)).fetchone()
            if not row:
                raise ValueError("指定的聊天室 ID 不存在；不可猜測歸屬")
            return explicit, "explicit_binding"
        candidates = self.db.execute("SELECT * FROM rooms WHERE title_key=?", (title_key(title),)).fetchall()
        # 只有完整名稱相符且至少兩個不同時間的實質訊息重疊才自動承接。
        supported = []
        for room in candidates:
            overlaps = set()
            for m in messages:
                if len(m["text"]) < 12 or re.search(r"\[(?:貼圖|照片|圖片|影片|檔案)\]", m["text"]):
                    continue
                if self.db.execute("SELECT 1 FROM messages WHERE room_id=? AND timestamp=? AND body_hash=?",
                                   (room["id"], m["timestamp"], digest(m["text"]))).fetchone():
                    overlaps.add(m["timestamp"])
            if len(overlaps) >= 2:
                supported.append(room["id"])
        if len(supported) == 1:
            return supported[0], "title_and_overlap"
        room_id = "room-" + uuid.uuid4().hex[:16]
        status = "needs_identity_review" if candidates else "new_title_provisional"
        self.db.execute("INSERT INTO rooms VALUES (?,?,?,?)", (room_id, title, title_key(title), status))
        return room_id, status

    def ingest(self, *, source, title, raw, messages, room_id=None):
        checksum = digest(raw)
        with self.db:
            previous = self.db.execute("SELECT * FROM captures WHERE source=?", (source,)).fetchone()
            if previous:
                if previous["sha256"] != checksum or previous["title"] != title:
                    raise ValueError("既有來源內容或聊天室名稱已變，停止覆寫")
                return self.receipt(previous, replay=True)
            selected, identity = self.room_for(title, messages, room_id)
            layout = [self.intern(line) for line in raw.splitlines(keepends=True)]
            counts, ids, added = Counter(), [], 0
            for m in messages:
                # 相同分鐘重複發出的相同字句保留出現次數，不能只用內容去重。
                key = (m["timestamp"], self.intern(m["text"]))
                counts[key] += 1
                cursor = self.db.execute("INSERT OR IGNORE INTO messages(room_id,timestamp,body_hash,occurrence) VALUES (?,?,?,?)",
                                         (selected, *key, counts[key]))
                added += cursor.rowcount
                row = self.db.execute("SELECT id FROM messages WHERE room_id=? AND timestamp=? AND body_hash=? AND occurrence=?",
                                      (selected, *key, counts[key])).fetchone()
                ids.append(row["id"])
            capture_id = "capture-" + uuid.uuid4().hex
            self.db.execute("INSERT INTO captures VALUES (?,?,?,?,?,?,?,?,?,?)", (
                capture_id, source, selected, title, checksum,
                zlib.compress(json.dumps(layout).encode()), json.dumps(ids), added,
                len(ids) - added, identity))
            row = self.db.execute("SELECT * FROM captures WHERE id=?", (capture_id,)).fetchone()
            if digest(self.restore(capture_id)) != checksum:
                raise ValueError("歷史庫原文重建驗證失敗")
            return self.receipt(row)

    def receipt(self, row, replay=False):
        return {"database": str(self.path), "captureId": row["id"], "roomId": row["room_id"],
                "title": row["title"], "sha256": row["sha256"],
                "newMessages": 0 if replay else row["added"],
                "duplicateMessages": len(json.loads(row["message_ids"])) if replay else row["duplicated"],
                "identityStatus": row["identity_status"], "replayed": replay,
                "dedupPrecision": "timestamp_exact_text_occurrence_without_LINE_message_id"}

    def restore(self, capture_id):
        row = self.db.execute("SELECT layout FROM captures WHERE id=?", (capture_id,)).fetchone()
        if not row:
            raise ValueError("找不到擷取紀錄")
        keys = json.loads(zlib.decompress(row["layout"]))
        return "".join(self.db.execute("SELECT text FROM texts WHERE hash=?", (key,)).fetchone()[0] for key in keys)

    def query(self, room_id, *, start=None, end=None, before_id=None, limit=None):
        where, args = ["m.room_id=?"], [room_id]
        if start:
            where.append("m.timestamp>=?")
            args.append(start)
        if end:
            where.append("m.timestamp<?")
            args.append(end)
        if before_id is not None:
            cursor = self.db.execute("SELECT timestamp FROM messages WHERE id=? AND room_id=?", (before_id, room_id)).fetchone()
            if not cursor:
                raise ValueError("回溯游標不屬於此聊天室")
            where.append("(m.timestamp<? OR (m.timestamp=? AND m.id<?))")
            args.extend([cursor[0], cursor[0], before_id])
        sql = "SELECT m.id,m.room_id AS roomId,m.timestamp,t.text FROM messages m JOIN texts t ON t.hash=m.body_hash WHERE " + " AND ".join(where)
        sql += " ORDER BY m.timestamp DESC,m.id DESC"
        if limit is not None:
            if limit < 1:
                raise ValueError("每頁筆數須為正數")
            sql += " LIMIT ?"
            args.append(limit)
        values = [dict(row) for row in reversed(self.db.execute(sql, args).fetchall())]
        for value in values:
            value["sourceCaptureIds"] = [row[0] for row in self.db.execute(
                "SELECT id FROM captures c WHERE c.room_id=? AND EXISTS (SELECT 1 FROM json_each(c.message_ids) WHERE value=?)",
                (room_id, value["id"]))]
        return values

    def review(self, room_id, start, end, context_hours=3):
        new = self.query(room_id, start=start, end=end)
        context_start = (datetime.fromisoformat(start) - timedelta(hours=context_hours)).isoformat()
        context = self.query(room_id, start=context_start, end=start) if new else []
        bounds = self.db.execute("SELECT MIN(timestamp),MAX(timestamp) FROM messages WHERE room_id=?", (room_id,)).fetchone()
        older = self.db.execute("SELECT COUNT(*) FROM messages WHERE room_id=? AND timestamp<?", (room_id, context_start)).fetchone()[0]
        return {"roomId": room_id, "windowStart": start, "windowEnd": end,
                "messages": new, "context": context, "olderMessagesAvailable": older,
                "earliestArchived": bounds[0], "latestArchived": bounds[1],
                "contextLookbackLimitHours": None, "contextStatus": "requires_topic_review" if new else "no_window_messages",
                "coverage": "captured_history_only", "summaryStatus": "pending_hermes_review"}


def archive_run(out: Path, result: dict, parse, *, compact=False):
    """在走訪結束後整理；不增加每一筆聊天室切換的等待。"""
    out = Path(out).resolve()
    if not any(entry.get("status") == "captured" for entry in result.get("entries", [])):
        return {"status": "no_captures", "newMessages": 0, "duplicateMessages": 0, "summaryStatus": "not_available"}
    history = History(out.parent.parent / "history" / "chat-history.sqlite3")
    receipts, reviews = [], {}
    try:
        for entry in result.get("entries", []):
            if entry.get("status") != "captured":
                continue
            source = str(out / f"chat-{entry['index']:02}.txt")
            existing = entry.get("archive")
            if existing:
                raw = history.restore(existing["captureId"])
            else:
                # 中斷後重跑也能從已提交的來源索引恢復，不依賴已精簡的 txt。
                committed = history.db.execute("SELECT id FROM captures WHERE source=?", (source,)).fetchone()
                if committed:
                    raw = history.restore(committed["id"])
                else:
                    raw = Path(entry["raw"]).read_bytes().decode("utf-8")
            if digest(raw) != entry["sha256"]:
                raise ValueError("來源雜湊不符，停止合併")
            messages = parse(raw)
            if not messages:
                raise ValueError("沒有可辨識的日期訊息，保留原始檔待確認")
            receipt = history.ingest(source=source, title=entry["title"], raw=raw,
                                     messages=messages, room_id=entry.get("archiveRoomId"))
            entry["archive"] = receipt
            receipts.append(receipt)
            review = history.review(receipt["roomId"], result["windowStart"], result["windowEnd"], result.get("contextHours", 3))
            review.update(title=entry["title"], identityStatus=receipt["identityStatus"], captureId=receipt["captureId"])
            review["captureIds"] = reviews.get(receipt["roomId"], {}).get("captureIds", []) + [receipt["captureId"]]
            reviews[receipt["roomId"]] = review
            if compact:
                # 先提交資料庫並逐字重建核對，再以小型來源索引取代重複的全文。
                ref = out / f"chat-{entry['index']:02}.archive.json"
                ref.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
                entry["archiveRef"] = str(ref)
                if entry.get("raw"):
                    path = Path(entry["raw"])
                    if path.exists() and digest(path.read_bytes().decode("utf-8")) == receipt["sha256"]:
                        path.unlink()
                    entry.pop("raw", None)
                (out / f"window-{entry['index']:02}.json").write_text(json.dumps({
                    "title": entry["title"], "roomId": receipt["roomId"],
                    "database": str(history.path), "captureId": receipt["captureId"],
                    "windowStart": result["windowStart"], "windowEnd": result["windowEnd"],
                    "contextLookbackLimitHours": None,
                }, ensure_ascii=False, indent=2), encoding="utf-8")
        packet = {"windowStart": result["windowStart"], "windowEnd": result["windowEnd"],
                  "database": str(history.path), "rooms": list(reviews.values()), "summaryStatus": "pending_hermes_review",
                  "coverage": "本次成功走訪與已保存歷史；不代表全部 LINE 聊天室"}
        packet_path = out / "review-input.json"
        packet_path.write_text(json.dumps(packet, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"status": "completed", "database": str(history.path), "reviewInput": str(packet_path),
                "newMessages": sum(r["newMessages"] for r in receipts),
                "duplicateMessages": sum(r["duplicateMessages"] for r in receipts),
                "identityReviewCount": sum(r["identityStatus"] == "needs_identity_review" for r in receipts),
                "summaryStatus": "pending_hermes_review"}
    finally:
        history.close()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("rooms")
    restore = commands.add_parser("restore")
    restore.add_argument("--capture", required=True)
    query = commands.add_parser("query")
    query.add_argument("--room", required=True)
    query.add_argument("--start")
    query.add_argument("--end")
    query.add_argument("--before-id", type=int)
    query.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("歷史庫尚不存在")
    h = History(args.db)
    try:
        if args.command == "restore":
            print(h.restore(args.capture), end="")
        elif args.command == "rooms":
            print(json.dumps([dict(row) for row in h.db.execute("SELECT * FROM rooms")], ensure_ascii=False))
        else:
            values = h.query(args.room, start=args.start, end=args.end, before_id=args.before_id, limit=args.limit)
            print(json.dumps({"messages": values, "nextBeforeId": values[0]["id"] if values else None}, ensure_ascii=False))
    finally:
        h.close()


if __name__ == "__main__":
    main()
