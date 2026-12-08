#!/usr/bin/env python3
"""Hermes 的本機、有界 LINE 唯讀批次控制器。禁止輸入、貼上與傳送。"""
from __future__ import annotations
import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

VERSION = "2026-09-13.3"
TZ = ZoneInfo("Asia/Taipei")


class Blocked(RuntimeError):
    pass


def save(path, data):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def title_key(text):
    text = re.split(r"\.{3}|…|⋯", text, maxsplit=1)[0]
    text = re.sub(r"[（(][\d,]+[）)]\s*$", "", text)
    return re.sub(r"[\s…\.()（）]", "", text).lower()


def same_title(a, b):
    a, b = title_key(a), title_key(b)
    return min(len(a), len(b)) >= 2 and (a.startswith(b) or b.startswith(a))


def sidebar_rows(ocr, width, height):
    """以清單時間與同列標題定位；不使用固定列距或離屏 AXCell。"""
    pattern = re.compile(r"((?:上午|下午)?\s*\d{1,2}:\d{2}|昨天|今天|星期.|週.|\d{1,2}[/.]\d{1,2})$")
    times = []
    for row in ocr:
        match = pattern.search(row["text"].strip())
        if (match and width*.105 < row["x"] < width*.31
                and row["x"]+row["w"] > width*.25
                and height*.12 < row["y"] < height*.89):
            times.append(dict(row, stamp=match.group(1).strip()))
    result = []
    for stamp in sorted(times, key=lambda r: r["y"]):
        titles = [r for r in ocr if width*.105 < r["x"] < width*.20
                  and abs(r["y"]-stamp["y"]) < height*.013]
        if not titles:
            continue
        row = min(titles, key=lambda r: r["x"])
        title = pattern.sub("", row["text"]).strip()
        result.append(dict(title=title, listTime=stamp["stamp"],
                           x=round(row["x"]+min(row["w"]/2, 55)),
                           y=round(row["y"]+row["h"]/2)))
    return result


def parse_messages(content):
    messages, current_date = [], None
    for line in content.splitlines():
        date = re.fullmatch(r"(\d{4})[./年-](\d{1,2})[./月-](\d{1,2})(?:日)?\s*(?:星期.|週.)?", line.strip())
        if date:
            current_date = tuple(map(int, date.groups()))
            continue
        match = re.match(r"^(\d{2}):(\d{2})[\t ]+(.+)$", line)
        if match and current_date:
            hour, minute = map(int, match.group(1, 2))
            stamp = datetime(*current_date, hour, minute, tzinfo=TZ)
            messages.append(dict(timestamp=stamp.isoformat(), text=match.group(3)))
        elif messages:
            messages[-1]["text"] += "\n" + line
    return messages


def filter_window(messages, start, end):
    selected = [m for m in messages if start <= datetime.fromisoformat(m["timestamp"]) < end]
    bridge = []
    if selected:
        first = messages.index(selected[0])
        bridge = messages[max(0, first-3):first]
    return dict(messages=selected, contextBridge=bridge,
                lowerBoundaryCovered=bool(messages and datetime.fromisoformat(messages[0]["timestamp"]) < start))


def matches_latest_list_time(messages, label, now):
    if not messages:
        return False
    latest = datetime.fromisoformat(messages[-1]["timestamp"])
    match = re.fullmatch(r"(上午|下午)?\s*(\d{1,2}):(\d{2})", label.strip())
    if match:
        period, hour, minute = match.groups()
        hour, minute = int(hour), int(minute)
        if period:
            hour = hour % 12 + (12 if period == "下午" else 0)
        return latest.date() == now.date() and (latest.hour, latest.minute) == (hour, minute)
    if label.strip() == "昨天":
        return latest.date() == (now-timedelta(days=1)).date()
    return False


class Walker:
    def __init__(self, config, out, start, end, count):
        self.config, self.out, self.start, self.end, self.count = config, out, start, end, count
        self.ocr_bin = config["ocrBinary"]
        self.backend = None
        self.snapshot = 0
        self.last_clipboard = None
        self.clipboard_changed = False
        self.data = dict(version=VERSION, windowStart=start.isoformat(), windowEnd=end.isoformat(),
                         requested=count, planned=[], visits=[], status="running",
                         scope="目前清單最近15列上限；釘選仍讀取後依訊息時間篩選；略過計入上限",
                         outgoingAudit="not_independently_verified", startedAt=datetime.now(TZ).isoformat())

    def persist(self):
        save(self.out/"result.json", self.data)

    def check(self, result):
        if not result.ok:
            raise Blocked(result.message)

    def capture(self):
        state = self.backend.capture("som", "LINE")
        if state.app != "LINE" or state.width < 640 or state.height < 480 or not state.png_b64:
            raise Blocked("LINE 主視窗證據不足")
        self.snapshot += 1
        image = self.out/f"screen-{self.snapshot:03}.png"
        image.write_bytes(base64.b64decode(state.png_b64))
        ocr = json.loads(subprocess.check_output([self.ocr_bin, str(image)], timeout=15))
        save(image.with_suffix(".ocr.json"), ocr)
        rows = sidebar_rows(ocr, state.width, state.height)
        return state, image, ocr, rows

    def scroll_list(self, observation, direction, amount):
        state, image, ocr, rows = observation
        if not rows:
            raise Blocked("清單沒有可辨識標題與時間；不猜測捲動位置")
        row = rows[0] if direction == "up" else rows[-1]
        result = self.backend.call_tool("scroll", dict(
            pid=self.backend._active_pid, window_id=self.backend._active_window_id,
            x=row["x"], y=row["y"], direction=direction, by="page", amount=amount,
            delivery_mode="foreground"))
        if result.get("isError"):
            raise Blocked("清單捲動失敗")
        return self.capture()

    def prepare_plan(self):
        observation = self.capture()
        observation = self.scroll_list(observation, "up", 50)
        top = [title_key(r["title"]) for r in observation[3]]
        verified = self.scroll_list(observation, "up", 1)
        if not top or top != [title_key(r["title"]) for r in verified[3]]:
            raise Blocked("清單頂端尚未穩定；停止而非連續導航")
        self.data["topEvidence"] = str(verified[1])
        observation = verified
        seen = set()
        for page in range(3):
            for row in observation[3]:
                key = title_key(row["title"])
                if key in seen:
                    continue
                seen.add(key)
                self.data["planned"].append(dict(row, evidence=str(observation[1])))
                if len(self.data["planned"]) == self.count:
                    self.persist()
                    return self.scroll_list(observation, "up", 50)
            if page < 2:
                observation = self.scroll_list(observation, "down", 18)
        raise Blocked("三頁內不足目標數量或標題辨識不足；未開始複製")

    def composer(self, observation):
        state, image, ocr, rows = observation
        composers = [e for e in state.elements if e.role == "AXTextArea"]
        if len(composers) != 1:
            return None
        # 以 AX 輸入框實際範圍檢查 OCR；不把上方歷史訊息誤認為草稿。
        placeholder = {"輸入訊息", "输入讯息", "message", "input message"}
        text = composers[0].label.strip()
        if text and text.lower() not in placeholder:
            return True
        windows = [e for e in state.elements if e.role == "AXWindow"]
        if len(windows) != 1:
            return None
        wx, wy, ww, wh = windows[0].bounds
        x, y, w, h = composers[0].bounds
        if min(ww, wh, w, h) <= 0:
            return None
        left, top = (x-wx)*state.width/ww, (y-wy)*state.height/wh
        right, bottom = left+w*state.width/ww, top+h*state.height/wh
        lower_text = [r for r in ocr if left <= r["x"]+r["w"]/2 <= right
                      and top <= r["y"]+r["h"]/2 <= bottom
                      and r["text"].strip().lower() not in placeholder]
        return bool(lower_text)

    def header(self, observation):
        state, image, ocr, rows = observation
        headers = [r for r in ocr if state.width*.31 < r["x"] < state.width*.7
                   and state.height*.07 < r["y"] < state.height*.12]
        if not headers:
            raise Blocked("聊天室標頭無法辨識")
        return min(headers, key=lambda r: r["x"])["text"]

    def copy(self, observation):
        state, image, ocr, rows = observation
        cmd = [self.config["helperPython"], self.config["captureHelper"],
               "native-safe-point", "--screenshot", str(image)]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        point = json.loads(proc.stdout) if proc.stdout.strip() else {}
        if not point.get("safePoint"):
            return None, observation
        title = self.header(observation)
        self.check(self.backend.click(x=point["x"], y=point["y"]))
        focused = self.capture()
        if self.composer(focused) is not False or not same_title(title, self.header(focused)):
            raise Blocked("複製前焦點或草稿狀態改變")
        outputs = []
        for iteration in range(2):
            token = ("LINE_REVIEW_"+uuid.uuid4().hex).encode()
            subprocess.run(["pbcopy"], input=token, check=True)
            self.last_clipboard, self.clipboard_changed = token, True
            if iteration == 0:
                self.check(self.backend.key("cmd+a"))
            self.check(self.backend.key("cmd+c"))
            copied = subprocess.check_output(["pbpaste"])
            self.last_clipboard = copied
            if not copied.strip() or copied == token:
                raise Blocked("未取得聊天文字；不計入完成，也不改抄單則訊息")
            outputs.append(copied)
        if outputs[0] != outputs[1]:
            raise Blocked("兩次複製內容不一致")
        after = self.capture()
        if self.composer(after) is not False or not same_title(title, self.header(after)):
            raise Blocked("複製後聊天室或輸入框狀態不符")
        return outputs[0].decode("utf-8"), after

    def run(self):
        sys.path.insert(0, self.config["hermesRepo"])
        from tools.computer_use.cua_backend import CuaDriverBackend
        self.backend = CuaDriverBackend()
        begun = time.monotonic()
        try:
            self.backend.start()
            self.check(self.backend.focus_app("LINE", raise_window=True))
            subprocess.run([self.ocr_bin, "clipboard-save", str(self.out/"clipboard-original.json")], check=True)
            observation = self.prepare_plan()
            for index, candidate in enumerate(self.data["planned"], 1):
                found = []
                for page in range(3):
                    found = [r for r in observation[3] if same_title(r["title"], candidate["title"])]
                    if found:
                        break
                    observation = self.scroll_list(observation, "down", 18)
                if len(found) != 1:
                    raise Blocked("計畫中的聊天室消失、重排或名稱不唯一")
                row = found[0]
                self.check(self.backend.click(x=row["x"], y=row["y"]))
                observation = self.capture()
                title = self.header(observation)
                if not same_title(title, candidate["title"]):
                    raise Blocked("選取結果與計畫標題不符")
                visit = dict(index=index, title=title, screenshot=str(observation[1]),
                             status="skipped", reason="draft_or_unknown")
                if self.composer(observation) is False:
                    content, observation = self.copy(observation)
                    if content is None:
                        visit["reason"] = "no_safe_history_focus"
                    else:
                        messages = parse_messages(content)
                        if not messages:
                            raise Blocked("複製內容沒有可解析日期時間，不能作為時段回顧")
                        raw = self.out/f"chat-{index:02}.txt"
                        raw.write_text(content, encoding="utf-8")
                        selected = filter_window(messages, self.start, self.end)
                        selected["title"] = title
                        save(self.out/f"window-{index:02}.json", selected)
                        visit.update(status="captured", reason=None, raw=str(raw),
                                     sha256=hashlib.sha256(content.encode()).hexdigest(),
                                     messages=len(messages), inWindow=len(selected["messages"]),
                                     lowerBoundaryCovered=selected["lowerBoundaryCovered"],
                                     latestListTimeMatched=matches_latest_list_time(messages, row["listTime"], datetime.now(TZ)),
                                     copyEqualityVerified=True, composerEmptyAfter=True)
                self.data["visits"].append(visit)
                self.persist()
                print(json.dumps(dict(visited=index, captured=sum(v["status"]=="captured" for v in self.data["visits"]),
                                      elapsedSeconds=round(time.monotonic()-begun, 2))), flush=True)
            self.data["status"] = "visited"
        except Exception as error:
            self.data["status"], self.data["error"] = "blocked", str(error)
        finally:
            if self.clipboard_changed:
                if subprocess.check_output(["pbpaste"]) == self.last_clipboard:
                    result = subprocess.run([self.ocr_bin, "clipboard-restore", str(self.out/"clipboard-original.json")])
                    self.data["clipboardRestored"] = result.returncode == 0
                else:
                    self.data["clipboardRestored"] = False
                    self.data["clipboardNote"] = "外部剪貼簿已變更，保留使用者最新內容"
            self.backend.stop()
            self.data["elapsedSeconds"] = round(time.monotonic()-begun, 2)
            self.data["captured"] = sum(v["status"]=="captured" for v in self.data["visits"])
            self.data["skipped"] = len(self.data["visits"])-self.data["captured"]
            self.data["windowCoverageComplete"] = bool(self.data["status"]=="visited" and not self.data["skipped"]
                and all(v.get("lowerBoundaryCovered") and v.get("latestListTimeMatched") for v in self.data["visits"]))
            self.persist()
        return 0 if self.data["status"] == "visited" else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--count", type=int, choices=[1, 3, 15], default=15)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--confirmed", action="store_true")
    parser.add_argument("--config", type=Path, default=Path.home()/".hermes/line-review-config.json")
    args = parser.parse_args()
    if not args.confirmed:
        parser.error("本次執行須已有使用者確認")
    start = datetime.strptime(args.start, "%Y%m%dT%H%M").replace(tzinfo=TZ)
    end = datetime.strptime(args.end, "%Y%m%dT%H%M").replace(tzinfo=TZ)
    if (end-start).total_seconds() != 3600:
        parser.error("時間窗須固定為一小時")
    config = json.loads(args.config.read_text())
    os.umask(0o077)
    lock = Path(config["lockFile"])
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("另一個 LINE 走訪正在執行")
        subprocess.run([config["helperPython"], "-c", "from PIL import Image"], check=True)
        args.out.mkdir(parents=True, exist_ok=False)
        walker = Walker(config, args.out, start, end, args.count)
        result = walker.run()
        print(json.dumps(dict(status=walker.data["status"], visited=len(walker.data["visits"]),
                              captured=walker.data["captured"], skipped=walker.data["skipped"],
                              error=walker.data.get("error"), output=str(args.out)), ensure_ascii=False))
        return result


if __name__ == "__main__":
    raise SystemExit(main())
