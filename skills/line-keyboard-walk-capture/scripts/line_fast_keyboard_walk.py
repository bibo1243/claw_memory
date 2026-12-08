#!/usr/bin/env python3
"""LINE 快速走訪：重啟後 Enter、安全空白點、Cmd+A/C、Shift+Tab×2、Down。"""
from __future__ import annotations

import argparse
import base64
from difflib import SequenceMatcher
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


TZ = ZoneInfo("Asia/Taipei")
VERSION = "2026-11-06.keyboard-39-ocr3x"
LINE_BUNDLE = "jp.naver.line.mac"
LINE_KEYCHAIN_SERVICE = "org.tkcy.line-fast-walk"
LINE_KEYCHAIN_ACCOUNT = "line-login"


def first_existing(*candidates: Path) -> Path:
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def environment_path(name: str, fallback: Path) -> Path:
    value = os.environ.get(name, "").strip()
    return Path(value) if value else fallback


HERMES_REPO = first_existing(
    environment_path("LINE_FAST_HERMES_REPO", Path.home() / "__no-hermes-repo__"),
    Path.home() / ".local/share/hermes-agent",
    Path.home() / ".hermes/hermes-agent",
)
LINE_FAST_RUNTIME = first_existing(
    environment_path("LINE_FAST_RUNTIME", Path.home() / "__no-line-fast-runtime__"),
    Path.home() / ".hermes/line-fast-walk",
    Path.home() / "Library/CloudStorage/OneDrive-TKCY (2026-6-27 下午3:16)/個人app/line-message-memory",
)
OCR_BINARY = first_existing(
    environment_path("LINE_FAST_OCR_BINARY", Path.home() / "__no-line-fast-ocr__"),
    LINE_FAST_RUNTIME / "line_review_ocr",
    Path.home() / ".hermes/line-hourly-runs/line_review_ocr",
)
COPYLESS_PAUSER = Path(__file__).with_name("copyless_pause_hotkey.py")
SYSTEM_PYTHON = first_existing(Path("/opt/homebrew/bin/python3"), Path("/usr/bin/python3"))
CAPTURE_HELPER = first_existing(
    environment_path("LINE_FAST_CAPTURE_HELPER", Path.home() / "__no-line-fast-helper__"),
    LINE_FAST_RUNTIME / "line_keyboard_walk_copy.py",
)
BRIDGE_REQUEST = os.environ.get("LINE_FAST_BRIDGE_REQUEST")
BRIDGE_ACK = os.environ.get("LINE_FAST_BRIDGE_ACK")
LINE_FRONTMOST_CACHE_SECONDS = 1.5
_line_frontmost_verified_at = 0.0


class Blocked(RuntimeError):
    pass


def atomic_json(path: Path, value: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def clean_ocr_title(value: str) -> str:
    """Remove small LINE icon fragments that OCR attaches to the chat title."""
    title = re.sub(r"\s+", " ", value).strip()
    title = re.sub(r"^[^0-9A-Za-z@\u3400-\u9fff]+", "", title).strip()
    title = re.sub(r"\s*』[A-Za-z0-9囚心公]{1,2}$", "", title).strip()
    title = re.sub(r"(?<=[）)])\s*[-–A-Za-z0-9囚心公]{1,3}$", "", title).strip()
    title = re.sub(r"\s*[-–]\s*[A-Za-z囚心公]{1,2}$", "", title).strip()
    return title


def same_ocr_title(left: str, right: str) -> bool:
    """Compare two fresh OCR reads without treating tiny glyph noise as navigation."""
    left_clean = re.sub(r"\s+", "", clean_ocr_title(left))
    right_clean = re.sub(r"\s+", "", clean_ocr_title(right))
    if left_clean == right_clean:
        return True
    # Short personal names occasionally differ by one visually similar middle
    # character between two consecutive OCR frames (for example 淨/靜).  The
    # first and last characters must still agree, so a real navigation remains
    # a hard stop while this deterministic OCR jitter does not abort the run.
    if (len(left_clean) == len(right_clean) >= 3
            and left_clean[0] == right_clean[0]
            and left_clean[-1] == right_clean[-1]
            and sum(a != b for a, b in zip(left_clean, right_clean)) == 1):
        return True
    # Long personal chat labels commonly contain a phone-number-like suffix.
    # Vision can misread one Han glyph and the final Latin glyph in consecutive
    # frames (for example 雲/零 and C/G).  A shared long digit run is a stable
    # identifier here, while a genuinely different chat will not pass it.
    left_digit_runs = re.findall(r"\d{6,}", left_clean)
    right_digit_runs = re.findall(r"\d{6,}", right_clean)
    mismatches = sum(a != b for a, b in zip(left_clean, right_clean)) + abs(len(left_clean) - len(right_clean))
    if (len(left_clean) >= 10 and len(right_clean) >= 10
            and set(left_digit_runs).intersection(right_digit_runs)
            and mismatches <= 2):
        return True
    for closing in ("）", ")"):
        if closing in left_clean and closing in right_clean:
            left_core, left_suffix = left_clean.rsplit(closing, 1)
            right_core, right_suffix = right_clean.rsplit(closing, 1)
            if left_core == right_core and len(left_suffix) <= 2 and len(right_suffix) <= 2:
                return True
    if min(len(left_clean), len(right_clean)) < 4:
        return False
    common_prefix = os.path.commonprefix((left_clean, right_clean))
    if len(common_prefix) >= 8 and max(len(left_clean) - len(common_prefix), len(right_clean) - len(common_prefix)) <= 2:
        return True
    return SequenceMatcher(None, left_clean, right_clean).ratio() >= .94


def header_from_ocr(rows: list[dict], width: int, height: int) -> str:
    sidebar_times = [row.get("x", 0) for row in rows
                     if row.get("x", 0) < width * .30
                     and re.fullmatch(r"(?:上午|下午)\s*\d{1,2}:\d{2}", row.get("text", "").strip())]
    divider_guard = max(width * .26,
                        (max(sidebar_times) + width * .05) if sidebar_times else 0)
    # Vision sometimes merges the sidebar sort/collapse icons with the
    # right-hand title. Recover only this explicit icon-prefixed crossing row.
    recovered = []
    for row in rows:
        text = str(row.get("text", "")).strip()
        if (divider_guard - width * .05 < row.get("x", 0) <= divider_guard
                < row.get("x", 0) + row.get("w", 0)
                and height * .055 < row.get("y", 0) < height * .115
                and re.match(r"^[T仁↑↓↕]*\s*[<‹〈]\s*[\u3400-\u9fffA-Za-z0-9]", text)):
            row = dict(row, x=divider_guard + 1,
                       text=re.sub(r"^[T仁↑↓↕]*\s*[<‹〈]\s*", "", text))
        recovered.append(row)
    rows = recovered
    candidates = [row for row in rows
                  if divider_guard < row.get("x", 0) < width * .72
                  and height * .055 < row.get("y", 0) < height * .115
                  and len(row.get("text", "").strip()) >= 2]
    if not candidates:
        raise Blocked("無法從新鮮截圖辨識目前聊天室名稱")
    first = min(candidates, key=lambda row: (row["x"], row["y"]))
    same_line = sorted((row for row in candidates if abs(row["y"] - first["y"]) <= 5),
                       key=lambda row: row["x"])
    return clean_ocr_title(" ".join(row["text"].strip() for row in same_line))


HEADER_OCR_SCALE = 3


def header_from_screenshot(screenshot: Path, point: dict | None = None) -> str:
    """只辨識實際聊天分隔線右方的標題，排除側欄圖示與時間。"""
    point = point or history_gutter_point(screenshot)
    width, height = point["width"], point["height"]
    left, top = int(point["dividerX"]) + 2, int(height * .055)
    right, bottom = int(width * .90), int(height * .13)
    crop = screenshot.with_suffix(".header.png")
    subprocess.run([str(SYSTEM_PYTHON), "-c",
                    "from PIL import Image; import sys; a=sys.argv; c=Image.open(a[1]).convert('RGB').crop(tuple(map(int,a[4:]))); z=int(a[3]); c.resize((c.width*z,c.height*z),Image.LANCZOS).save(a[2])",
                    str(screenshot), str(crop), str(HEADER_OCR_SCALE), str(left), str(top), str(right), str(bottom)],
                   check=True, capture_output=True, timeout=5)
    try:
        rows = json.loads(subprocess.check_output([str(OCR_BINARY), str(crop)], timeout=15))
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError) as error:
        raise Blocked(f"聊天室標題區 OCR 失敗：{error}") from error
    # OCR ran on the enlarged crop; keep every later geometry check in crop pixels.
    for row in rows:
        for key in ("x", "y", "w", "h"):
            if key in row:
                row[key] = row[key] / HEADER_OCR_SCALE
    atomic_json(screenshot.with_suffix(".header.json"),
                {"bounds": [left, top, right, bottom], "rows": rows})
    candidates = [r for r in rows if len(clean_ocr_title(r.get("text", ""))) >= 2]
    if not candidates:
        raise Blocked("無法從新鮮截圖的聊天室標題區辨識名稱")
    left_edge = min(r["x"] for r in candidates)
    first = min((r for r in candidates if r["x"] <= left_edge + 24), key=lambda r: (r["y"], r["x"]))
    # 短標題不能跳到右端按鈕；只合併相鄰同列文字。
    if first["x"] > width * .12:
        raise Blocked("聊天室標題區只辨識到右側按鈕")
    parts, edge = [first["text"].strip()], first["x"] + first["w"]
    for row in sorted(candidates, key=lambda r: r["x"]):
        if row is first or row["x"] <= first["x"]:
            continue
        if abs(row["y"] - first["y"]) <= 5 and row["x"] - edge <= 24:
            parts.append(row["text"].strip())
            edge = row["x"] + row["w"]
    # LINE wraps long titles onto a second line that starts at the same left edge.
    for row in sorted(candidates, key=lambda r: r["y"]):
        if row is not first and 12 <= row["y"] - first["y"] <= 50 and abs(row["x"] - first["x"]) <= 24:
            parts.append(row["text"].strip())
            break
    return clean_ocr_title(" ".join(parts))


def login_screen_visible(rows: list[dict], width: int, height: int) -> bool:
    """Identify LINE's login pane even when OCR misses the masked password label."""
    text = " ".join(str(row.get("text", "")) for row in rows)
    login_markers = ("自動登入", "重設密碼", "使用行動條碼登入", "使用智慧手機登入")
    return (
        "LINE" in text
        and sum(marker in text for marker in login_markers) >= 2
        and any("@" in str(row.get("text", "")) for row in rows)
        and width >= 640
        and height >= 480
    )


def chat_workspace_ready(rows: list[dict], width: int, height: int) -> bool:
    """Require both the chat list and a real right-hand header before walking."""
    if not chat_list_ready(rows, width, height):
        return False
    try:
        return bool(header_from_ocr(rows, width, height))
    except Blocked:
        return False


def chat_list_ready(rows: list[dict], width: int, height: int) -> bool:
    """Recognize LINE's loaded chat list even before Enter selects its first room."""
    has_chat_search = any(
        "搜尋聊天" in str(row.get("text", "")) or "搜索聊天" in str(row.get("text", ""))
        for row in rows
    )
    if not has_chat_search:
        return False
    return any(
        width * .04 < float(row.get("x", 0)) < width * .32
        and height * .12 < float(row.get("y", 0)) < height * .92
        and len(str(row.get("text", "")).strip()) >= 2
        for row in rows
    )


def parse_transcript(text: str) -> list[dict]:
    date = None
    messages: list[dict] = []
    for line in text.splitlines():
        match_date = re.fullmatch(r"(\d{4})[./年-](\d{1,2})[./月-](\d{1,2})(?:日)?\s*(?:星期.|週.)?", line.strip())
        if match_date:
            date = tuple(map(int, match_date.groups()))
            continue
        match_message = re.match(r"^(\d{2}):(\d{2})[\t ]+(.+)$", line)
        if match_message and date:
            hour, minute = map(int, match_message.group(1, 2))
            messages.append({
                "timestamp": datetime(*date, hour, minute, tzinfo=TZ).isoformat(),
                "text": match_message.group(3),
            })
        elif messages and line.strip():
            messages[-1]["text"] += "\n" + line
    return messages


def slice_hours(messages: list[dict], start: datetime, end: datetime, context_hours: int) -> dict:
    in_window = [message for message in messages if start <= datetime.fromisoformat(message["timestamp"]) < end]
    context_start = start - timedelta(hours=context_hours)
    context = [message for message in messages if context_start <= datetime.fromisoformat(message["timestamp"]) < start]
    return {
        "messages": in_window,
        "context": context,
        "contextAvailable": bool(context),
        "needsManualContextReview": bool(in_window) and not bool(context),
    }


def history_gutter_point(screenshot: Path) -> dict:
    """Resolve the user-approved inert focus point from this fresh screenshot."""
    completed = subprocess.run(
        [str(SYSTEM_PYTHON), str(CAPTURE_HELPER), "native-history-gutter-point", "--screenshot", str(screenshot)],
        capture_output=True,
        text=True,
        timeout=5,
    )
    try:
        point = json.loads(completed.stdout) if completed.stdout.strip() else {}
    except json.JSONDecodeError as error:
        raise Blocked("安全空白點檢查沒有回傳有效結果") from error
    if completed.returncode != 0 or point.get("safePoint") is not True:
        reason = point.get("error", "unknown")
        raise Blocked(f"無法確認聊天分隔線右側的安全空白點：{reason}")
    if point.get("region") != "history_top_left_corner":
        raise Blocked("安全焦點不在訊息歷史區左上角")
    return point


def bridge_action(action: str, **arguments: object) -> None:
    """Ask the already-authorized Swift app to emit one bounded input event."""
    global _line_frontmost_verified_at
    if not BRIDGE_REQUEST or not BRIDGE_ACK:
        raise Blocked("LINE 快速走訪的按鍵橋接未啟動")
    now = time.monotonic()
    if now - _line_frontmost_verified_at > LINE_FRONTMOST_CACHE_SECONDS:
        if not activate_line():
            raise Blocked("送出輸入前無法確認 LINE 位於最前景")
        _line_frontmost_verified_at = time.monotonic()
    request_path, ack_path = Path(BRIDGE_REQUEST), Path(BRIDGE_ACK)
    request_id = uuid.uuid4().hex
    atomic_json(request_path, {"id": request_id, "action": action, **arguments})
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        try:
            ack = json.loads(ack_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            time.sleep(.002)
            continue
        if ack.get("id") != request_id:
            time.sleep(.002)
            continue
        if ack.get("ok") is not True:
            raise Blocked(f"LINE 快速走訪輸入失敗：{ack.get('error', 'unknown')}")
        return
    raise Blocked("LINE 快速走訪輸入橋接逾時")


def line_process_ids() -> list[int]:
    """Return only real LINE process ids, never a stale accessibility handle."""
    lookup = subprocess.run(
        ["/usr/bin/pgrep", "-f", r"^/Applications/LINE\.app/Contents/MacOS/LINE$"],
        capture_output=True,
        text=True,
        timeout=2,
    )
    return [int(value) for value in lookup.stdout.split() if value.isdigit()]


def wait_for_line_exit(timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not line_process_ids():
            return True
        time.sleep(.08)
    return not line_process_ids()


def line_real_window_count() -> int:
    """Ask macOS for actual LINE windows; CuaDriver can briefly retain a stale id."""
    script = (
        'tell application "System Events"\n'
        '  if exists process "LINE" then return count of windows of process "LINE"\n'
        '  return 0\n'
        'end tell'
    )
    try:
        completed = subprocess.run(
            ["/usr/bin/osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=3,
        )
        return int(completed.stdout.strip()) if completed.returncode == 0 else 0
    except (ValueError, subprocess.TimeoutExpired):
        return 0


def quit_running_line(backend) -> None:
    """Close LINE and prove its process ended before a fresh launch.

    A successful menu invocation only confirms macOS accepted the click.  It
    does not prove LINE closed; treating it as proof left the old blank window
    process alive and caused later walks to capture a white frame.
    """
    if not line_process_ids():
        return
    last_error = ""
    for attempt in range(3):
        activate_line()
        time.sleep(.12)
        focused = backend.focus_app("LINE", raise_window=True)
        if focused.ok:
            result = backend.call_tool("invoke_menu", {
                "pid": backend._active_pid,
                "window_id": backend._active_window_id,
                "path": ["LINE", "結束應用程式"],
            })
            if not result.get("isError"):
                if wait_for_line_exit(4):
                    return
                last_error = "結束應用程式已送出，但 LINE 程序仍在執行"
            else:
                last_error = str(result.get("data") or result.get("error") or "未知錯誤")
        else:
            last_error = focused.message or "找不到可操作的 LINE 視窗"
        if attempt < 2:
            time.sleep(.15)

    fallback = subprocess.run(
        ["/usr/bin/osascript", "-e", f'tell application id "{LINE_BUNDLE}" to quit'],
        capture_output=True,
        text=True,
        timeout=3,
    )
    if wait_for_line_exit(5):
        return

    # This recovery only applies after both normal quit routes failed.  TERM
    # lets a frozen, windowless LINE process close normally; KILL is retained
    # only as a bounded last resort so the next scheduled run starts cleanly.
    for pid in line_process_ids():
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    if wait_for_line_exit(4):
        return
    lingering = line_process_ids()
    for pid in lingering:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if wait_for_line_exit(2):
        return
    detail = (fallback.stderr or fallback.stdout or "未知錯誤").strip()
    raise Blocked(f"LINE 無法結束：選單={last_error}；AppleScript={detail}；殘留程序={line_process_ids()}")


def activate_line() -> bool:
    """Activate LINE through macOS and verify the actual frontmost process."""
    frontmost_script = 'tell application "System Events" to get name of first application process whose frontmost is true'
    for attempt in range(3):
        try:
            frontmost = subprocess.run(
                ["/usr/bin/osascript", "-e", frontmost_script],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if frontmost.returncode == 0 and frontmost.stdout.strip() == "LINE":
                return True
        except subprocess.TimeoutExpired:
            pass
        try:
            subprocess.run(
                ["/usr/bin/osascript", "-e", f'tell application id "{LINE_BUNDLE}" to activate'],
                capture_output=True,
                text=True,
                timeout=3,
            )
        except subprocess.TimeoutExpired:
            if attempt == 0:
                try:
                    subprocess.run(["/usr/bin/open", "-b", LINE_BUNDLE], timeout=3)
                except subprocess.TimeoutExpired:
                    pass
        time.sleep(.08)
    try:
        frontmost = subprocess.run(
            ["/usr/bin/osascript", "-e", frontmost_script],
            capture_output=True,
            text=True,
            timeout=3,
        )
    except subprocess.TimeoutExpired:
        return False
    return frontmost.returncode == 0 and frontmost.stdout.strip() == "LINE"


class KeyboardWalker:
    def __init__(self, *, out: Path, count: int, hours: int, context_hours: int):
        self.out = out
        self.count = count
        self.hours = hours
        self.context_hours = context_hours
        self.backend = None
        self.screenshot_index = 0
        self.original_clipboard: Path | None = None
        self.last_clipboard: bytes | None = None
        self.copyless_suspended_pids: list[int] = []
        self.copyless_was_paused: bool | None = None
        self.data = {
            "version": VERSION,
            "requestedChats": count,
            "reviewHours": hours,
            "contextHours": context_hours,
            "method": ["restart_line", "pause_copyless_recording", "wait_5_seconds", "enter", "screenshot_ocr_title", "resolve_history_top_left", "single_safe_click", "settle_and_verify", "cmd+a", "cmd+c", "shift+tab", "shift+tab", "down"],
            "status": "running",
            "entries": [],
            "startedAt": datetime.now(TZ).isoformat(),
            "outgoingAudit": "not_independently_verified",
        }

    def persist(self) -> None:
        atomic_json(self.out / "result.json", self.data)

    def require(self, action) -> None:
        if not action.ok:
            raise Blocked(action.message)

    def press(self, key: str) -> None:
        """Send one approved key through the already-authorized Swift app."""
        bridge_action("key", key=key)

    def capture(self) -> tuple[Path, list[dict], object]:
        # The first paint after Enter can briefly expose a stale window entry
        # even though LINE is visible.  Retrying this read-only capture keeps
        # the keyboard sequence unchanged and avoids treating that paint frame
        # as a stopped walk.
        state = None
        for attempt in range(10):
            candidate = self.backend.capture("vision", "LINE")
            if candidate.app == "LINE" and candidate.width >= 640 and candidate.height >= 480 and candidate.png_b64:
                state = candidate
                break
            if attempt < 9:
                activate_line()
                self.backend.focus_app("LINE", raise_window=False)
                time.sleep(.08)
        if state is None:
            observed = candidate if "candidate" in locals() else None
            raise Blocked(
                "LINE 主視窗未準備完成"
                f"（app={getattr(observed, 'app', '')!r}，"
                f"尺寸={getattr(observed, 'width', 0)}×{getattr(observed, 'height', 0)}）"
            )
        self.screenshot_index += 1
        image = self.out / f"screen-{self.screenshot_index:03}.png"
        image.write_bytes(base64.b64decode(state.png_b64))
        try:
            rows = json.loads(subprocess.check_output([str(OCR_BINARY), str(image)], timeout=15))
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError) as error:
            raise Blocked(f"聊天室名稱 OCR 失敗：{error}") from error
        atomic_json(image.with_suffix(".ocr.json"), rows)
        return image, rows, state

    def composer_has_text(self, rows: list[dict], width: int, height: int) -> bool | None:
        """Read draft text from the already-created full-screen OCR result.

        The former helper only reported whether the composer *existed*, which
        made every chat look like it had a draft.  A real draft sits in the
        right-hand composer band; LINE's empty placeholder is excluded.
        """
        candidates = [
            str(row.get("text", "")).strip()
            for row in rows
            if width * .25 <= float(row.get("x", 0)) <= width * .92
            and height * .84 <= float(row.get("y", 0)) <= height * .92
        ]
        if not candidates:
            return None
        placeholders = ("輸入訊息", "输入消息", "輸入信息", "输入信息", "諭入訊息", "論入訊息")
        real = [text for text in candidates if text and not any(token in text for token in placeholders)]
        return bool(real)

    def restart_line(self) -> None:
        quit_running_line(self.backend)
        # Only launch after quit_running_line confirmed no old process remains.
        time.sleep(.08)
        launched = self.backend.launch_app(bundle_id=LINE_BUNDLE)
        started = time.monotonic()
        deadline = started + 60
        last_reopen = started - 3
        last_error = "LINE 啟動逾時"
        attempts = []
        while time.monotonic() < deadline:
            line_frontmost = activate_line()
            focused = self.backend.focus_app("LINE", raise_window=False)
            actual_windows = line_real_window_count()
            process_ids = line_process_ids()
            attempts.append({"elapsed": round(time.monotonic() - started, 2),
                             "frontmost": line_frontmost, "windowFound": focused.ok,
                             "actualWindowCount": actual_windows,
                             "processIds": process_ids,
                             "detail": focused.message})
            self.data["startupWindow"] = {"launchOk": getattr(launched, "ok", None),
                                          "attempts": attempts}
            self.persist()
            # A CuaDriver window id alone can be stale after a failed quit.
            # Do not continue until both macOS and CuaDriver see a real window.
            if line_frontmost and focused.ok and actual_windows > 0 and process_ids:
                return
            last_error = focused.message
            # 前景程序存在不代表主視窗存在；open 會要求既有 LINE 重開視窗。
            # 只在尚無視窗時恢復，不在正常逐房操作中重啟 LINE。
            if not focused.ok and time.monotonic() - last_reopen >= 3:
                restored = subprocess.run(["/usr/bin/open", "-b", LINE_BUNDLE],
                                           capture_output=True, text=True, timeout=5)
                attempts[-1]["reopenReturnCode"] = restored.returncode
                last_reopen = time.monotonic()
            time.sleep(.15)
        raise Blocked("等待 LINE 主視窗 60 秒仍未出現：" + last_error)

    def ensure_logged_in(self) -> None:
        """Fill the saved LINE account's password only when the login UI is visible."""
        # LINE may expose a valid native window before it paints its content.
        # Wait for an identifiable login or chat screen instead of classifying
        # the first all-white capture as a logout/failure.
        deadline = time.monotonic() + 20
        while True:
            screenshot, rows, state = self.capture()
            if chat_workspace_ready(rows, state.width, state.height):
                self.data["loginState"] = "already_logged_in"
                return
            # After a relaunch LINE often shows its chat list with the neutral
            # "開始聊天吧！" pane.  That is a successful login state; the normal
            # next Enter selects the first room, after which the header check runs.
            if chat_list_ready(rows, state.width, state.height):
                self.data["loginState"] = "already_logged_in_chat_unselected"
                return
            if login_screen_visible(rows, state.width, state.height):
                break
            if time.monotonic() >= deadline:
                raise Blocked("LINE 主視窗已開啟，但 20 秒內仍未載入登入頁或聊天清單")
            time.sleep(.5)
        password_rows = [
            row for row in rows
            if any(token in str(row.get("text", "")) for token in ("密碼", "密码"))
            and state.width * .2 <= float(row.get("x", 0)) <= state.width * .8
            and state.height * .15 <= float(row.get("y", 0)) <= state.height * .8
        ]
        keychain = subprocess.run(
            [
                "/usr/bin/security", "find-generic-password",
                "-s", LINE_KEYCHAIN_SERVICE,
                "-a", LINE_KEYCHAIN_ACCOUNT,
                "-w",
            ],
            capture_output=True,
            timeout=5,
        )
        password = keychain.stdout.rstrip(b"\r\n")
        if keychain.returncode != 0 or not password:
            password_file = LINE_FAST_RUNTIME / ".line-login-password"
            try:
                password = password_file.read_bytes().rstrip(b"\r\n")
            except OSError:
                password = b""
            if not password:
                raise Blocked("LINE 登入密碼尚未存入本機安全資料")

        password_environment = os.environ.copy()
        password_environment["LINE_LOGIN_PASSWORD"] = password.decode("utf-8")
        filled = subprocess.run(
            [
                "/usr/bin/osascript",
                "-e",
                'set loginPassword to system attribute "LINE_LOGIN_PASSWORD"\n'
                'tell application "System Events" to tell process "LINE" to tell window 1 to set value of text field 2 to loginPassword',
            ],
            capture_output=True,
            text=True,
            timeout=5,
            env=password_environment,
        )
        password_environment.pop("LINE_LOGIN_PASSWORD", None)
        if filled.returncode != 0:
            raise Blocked(f"LINE 密碼欄位自動填入失敗：{filled.stderr.strip() or 'unknown'}")
        self.press("enter")
        del password

        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            time.sleep(.2)
            _, fresh_rows, fresh_state = self.capture()
            if chat_list_ready(fresh_rows, fresh_state.width, fresh_state.height):
                self.data["loginState"] = "auto_login_completed"
                return
        raise Blocked("LINE 登入仍在處理，30 秒內未出現聊天清單；不會把登入頁誤當成聊天室走訪")

    def pause_copyless(self) -> None:
        status = subprocess.run(
            [str(SYSTEM_PYTHON), str(COPYLESS_PAUSER), "status"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if status.returncode == 0 and status.stdout.strip() in {"paused", "recording"}:
            self.copyless_was_paused = status.stdout.strip() == "paused"
            self.data["copylessWasPaused"] = self.copyless_was_paused
        completed = subprocess.run(
            [str(SYSTEM_PYTHON), str(COPYLESS_PAUSER), "pause"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if completed.returncode != 0 or completed.stdout.strip() != "paused":
            # Some CopyLess versions leave CFPreferences unreadable even when
            # the hotkey worked.  Suspend only its existing background process
            # for this run; resume it after restoring the user's clipboard.
            lookup = subprocess.run(
                ["/usr/bin/pgrep", "-f", r"^/Applications/CopyLess 2\.app/Contents/MacOS/CopyLess 2$"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            pids = [int(value) for value in lookup.stdout.split() if value.isdigit()]
            for pid in pids:
                os.kill(pid, signal.SIGSTOP)
            for pid in pids:
                state = subprocess.check_output(["/bin/ps", "-o", "state=", "-p", str(pid)], text=True, timeout=3).strip()
                if "T" not in state:
                    raise Blocked("CopyLess 2 無法暫停，停止走訪")
            self.copyless_suspended_pids = pids
            self.data["copylessPausedMethod"] = "temporary_process_suspension" if pids else "not_running"
        else:
            self.data["copylessPausedMethod"] = "alt+cmd+r_verified"
        self.data["copylessPaused"] = True

    def resume_copyless(self) -> None:
        for pid in self.copyless_suspended_pids:
            try:
                os.kill(pid, signal.SIGCONT)
            except ProcessLookupError:
                pass
        if self.copyless_suspended_pids:
            self.data["copylessResumed"] = True
        self.copyless_suspended_pids = []
        if self.data.get("copylessPausedMethod") == "alt+cmd+r_verified" and self.copyless_was_paused is False:
            completed = subprocess.run(
                [str(SYSTEM_PYTHON), str(COPYLESS_PAUSER), "resume"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.data["copylessResumed"] = completed.returncode == 0 and completed.stdout.strip() == "recording"

    def copy_current(self, screenshot: Path, expected_title: str, expected_draft: bool | None, point: dict | None = None) -> tuple[bytes, Path, dict]:
        point = point or history_gutter_point(screenshot)
        if point.get("officialAccount") is True:
            raise Blocked("官方帳號禁止點擊")
        bridge_action("click", x=point["x"], y=point["y"], windowWidth=point["width"], windowHeight=point["height"])
        # The fresh window capture itself supplies the focus-settle interval;
        # do not add a fixed sleep before verifying the title and composer.
        settled_screenshot, settled_rows, settled_state = self.capture()
        settled_title = header_from_screenshot(settled_screenshot)
        if not same_ocr_title(settled_title, expected_title):
            raise Blocked("安全點擊後聊天室名稱改變")

        token = ("LINE_FAST_" + uuid.uuid4().hex).encode()
        subprocess.run(["pbcopy"], input=token, check=True)
        self.last_clipboard = token
        self.press("cmd+a")
        self.press("cmd+c")
        # LINE publishes a copied selection to the pasteboard asynchronously.
        # Polling has no UI action and exits as soon as content arrives, so
        # ordinary chats retain the fastest path while dense chats get one
        # bounded second to finish their copy operation.
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            copied = subprocess.check_output(["pbpaste"])
            self.last_clipboard = copied
            if copied.strip() and copied != token:
                return copied, settled_screenshot, point
            time.sleep(.005)
        raise Blocked("Cmd+A / Cmd+C 一秒內沒有取得聊天內容")

    def move_next(self) -> None:
        self.press("shift+tab")
        self.press("shift+tab")
        self.press("down")

    def run(self) -> int:
        sys.path.insert(0, str(HERMES_REPO))
        from tools.computer_use.cua_backend import CuaDriverBackend
        started = time.monotonic()
        self.backend = CuaDriverBackend()
        try:
            self.backend.start()
            self.restart_line()
            # Pause CopyLess 2 only after LINE is open.  The helper emits the
            # real global keyboard chord and verifies the saved pause state.
            self.pause_copyless()
            self.original_clipboard = self.out / "clipboard-original.json"
            subprocess.run([str(OCR_BINARY), "clipboard-save", str(self.original_clipboard)], check=True)
            self.ensure_logged_in()
            time.sleep(5)
            now = datetime.now(TZ)
            window_start = now - timedelta(hours=self.hours)
            scheduled_path = self.out / "scheduled-window.json"
            if scheduled_path.exists():
                scheduled = json.loads(scheduled_path.read_text(encoding="utf-8"))
                window_start = datetime.fromisoformat(scheduled["start"])
                now = datetime.fromisoformat(scheduled["end"])
                if not window_start < now <= datetime.now(TZ):
                    raise Blocked("排程時間窗無效")
                self.data["reviewHours"] = (now - window_start).total_seconds() / 3600
                self.data["scheduledWindow"] = scheduled
            self.data["windowStart"] = window_start.isoformat()
            self.data["windowEnd"] = now.isoformat()
            # LINE can still be loading its chat list after the window first
            # appears.  Wait the observed five seconds, then send exactly one
            # Enter before the unchanged keyboard walk begins.
            self.press("enter")
            for index in range(1, self.count + 1):
                # LINE can show one paint frame without the right-hand header
                # immediately after Enter/relaunch.  Retake the screen only;
                # never add, remove, or substitute a keyboard command.
                for attempt in range(3):
                    screenshot, rows, state = self.capture()
                    try:
                        point = history_gutter_point(screenshot)
                        title = header_from_screenshot(screenshot, point)
                        break
                    except Blocked:
                        if attempt == 2:
                            raise
                        time.sleep(.03)
                draft = self.composer_has_text(rows, state.width, state.height)
                entry = {"index": index, "title": title, "screenshot": str(screenshot), "status": "skipped", "reason": None, "hasTextDraft": draft}
                history_focused = False
                if point.get("officialAccount") is True:
                    entry["reason"] = "official_account_unsafe_click"
                    entry["safePoint"] = None
                else:
                    copied, focused_screenshot, safe_point = self.copy_current(screenshot, title, draft, point)
                    history_focused = True
                    entry["focusScreenshot"] = str(focused_screenshot)
                    entry["safePoint"] = {"x": safe_point["x"], "y": safe_point["y"], "region": safe_point["region"]}
                    raw = self.out / f"chat-{index:02}.txt"
                    raw.write_bytes(copied)
                    messages = parse_transcript(copied.decode("utf-8"))
                    if not messages:
                        raise Blocked("複製內容沒有可辨識的日期時間")
                    filtered = slice_hours(messages, window_start, now, self.context_hours)
                    filtered["title"] = title
                    atomic_json(self.out / f"window-{index:02}.json", filtered)
                    entry.update({
                        "status": "captured",
                        "raw": str(raw),
                        "sha256": hashlib.sha256(copied).hexdigest(),
                        "messages": len(messages),
                        "inWindow": len(filtered["messages"]),
                        "contextMessages": len(filtered["context"]),
                        "draftObserved": draft,
                    })
                self.data["entries"].append(entry)
                self.persist()
                print(json.dumps({"index": index, "title": title, "status": entry["status"]}, ensure_ascii=False), flush=True)
                if index < self.count:
                    if not history_focused:
                        self.press("down")
                    else:
                        self.move_next()
            captured_count = sum(entry["status"] == "captured" for entry in self.data["entries"])
            if captured_count == self.count:
                self.data["status"] = "completed"
            elif captured_count:
                self.data["status"] = "partial"
                self.data["error"] = f"僅完成 {captured_count}/{self.count} 筆聊天室擷取"
            else:
                raise Blocked(f"{self.count} 筆聊天室均未取得聊天內容")
        except Exception as error:
            self.data["status"] = "blocked"
            self.data["error"] = str(error)
        finally:
            if self.original_clipboard and self.last_clipboard:
                try:
                    if subprocess.check_output(["pbpaste"]) == self.last_clipboard:
                        restore = subprocess.run([str(OCR_BINARY), "clipboard-restore", str(self.original_clipboard)])
                        self.data["clipboardRestored"] = restore.returncode == 0
                    else:
                        self.data["clipboardRestored"] = False
                        self.data["clipboardNote"] = "剪貼簿已由使用者或其他程式更新，保留新內容"
                except OSError:
                    self.data["clipboardRestored"] = False
            self.resume_copyless()
            if self.backend:
                self.backend.stop()
            # 全部 UI 動作及剪貼簿還原後才整理歷史，不拖慢聊天室切換。
            self.data["captureElapsedSeconds"] = round(time.monotonic() - started, 2)
            try:
                sys.path.insert(0, str(Path(__file__).resolve().parent))
                from chat_history import archive_run
                self.data["history"] = archive_run(self.out, self.data, parse_transcript, compact=True)
            except Exception as error:
                self.data["history"] = {"status": "failed", "error": str(error)}
                if self.data["status"] == "completed":
                    self.data["status"] = "captured_history_failed"
            self.data["elapsedSeconds"] = round(time.monotonic() - started, 2)
            self.data["captured"] = sum(entry["status"] == "captured" for entry in self.data["entries"])
            self.data["skipped"] = sum(entry["status"] == "skipped" for entry in self.data["entries"])
            self.data["finishedAt"] = datetime.now(TZ).isoformat()
            self.persist()
        return 0 if self.data["status"] == "completed" else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, required=True, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--hours", type=int, required=True, choices=range(1, 169), metavar="1..168")
    parser.add_argument("--context-hours", type=int, default=3, choices=range(0, 169), metavar="0..168")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--confirmed", action="store_true")
    args = parser.parse_args()
    if not args.confirmed:
        parser.error("須由視窗按下開始，才允許重啟及走訪 LINE")
    if not OCR_BINARY.is_file():
        parser.error("本機 OCR 工具尚未完成安裝")
    os.umask(0o077)
    lock_path = Path.home() / ".hermes/line-hourly-runs/.fast-keyboard.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("另一個 LINE 走訪正在執行")
        args.out.mkdir(parents=True, exist_ok=False)
        return KeyboardWalker(out=args.out, count=args.count, hours=args.hours, context_hours=args.context_hours).run()


if __name__ == "__main__":
    raise SystemExit(main())
