#!/usr/bin/env python3
"""Deterministic Google Calendar bulk adder for weaker models.

Input is a small JSON payload. The script resolves yearless dates, validates
weekday/time ranges, checks authentication, detects duplicates/conflicts,
creates only when --commit is supplied, and re-reads Calendar to verify.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
GWS_SKILL = HERMES_HOME / "skills" / "productivity" / "google-workspace"
GAPI = GWS_SKILL / "scripts" / "google_api.py"
GSETUP = GWS_SKILL / "scripts" / "setup.py"

CALENDAR_ALIASES = {
    "primary": "primary",
    "冠葦行程": "primary",
    "冠葦": "primary",
    "bibo1243@gmail.com": "primary",
    "慈光": "1383fae5b7204ef46d5fd09f338244740bff7449da5f137ea9fdb9a9f0a1d4de@group.calendar.google.com",
    "慈光暨附設機構": "1383fae5b7204ef46d5fd09f338244740bff7449da5f137ea9fdb9a9f0a1d4de@group.calendar.google.com",
}

WEEKDAYS = {
    "一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6,
    "mon": 0, "monday": 0, "tue": 1, "tuesday": 1, "wed": 2,
    "wednesday": 2, "thu": 3, "thursday": 3, "fri": 4, "friday": 4,
    "sat": 5, "saturday": 5, "sun": 6, "sunday": 6,
}


class CalendarInputError(ValueError):
    pass


@dataclass(frozen=True)
class NormalizedEvent:
    summary: str
    start: datetime
    end: datetime
    location: str = ""
    description: str = ""
    reminder_minutes: int | None = None

    def key(self) -> tuple[str, str, str, str]:
        return (
            self.summary.strip(),
            self.start.isoformat(),
            self.end.isoformat(),
            self.location.strip(),
        )

    def as_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "summary": self.summary,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "location": self.location,
            "description": self.description,
        }
        if self.reminder_minutes is not None:
            data["reminder_minutes"] = self.reminder_minutes
        return data


def emit(payload: dict[str, Any], exit_code: int = 0) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    raise SystemExit(exit_code)


def run_json(args: list[str]) -> Any:
    result = subprocess.run(
        [sys.executable, str(GAPI), *args],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Google API command failed")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Google API returned non-JSON output: {result.stdout[:500]}") from exc


def check_auth() -> str:
    if not GAPI.exists() or not GSETUP.exists():
        raise RuntimeError(f"google-workspace skill not found under {GWS_SKILL}")
    result = subprocess.run(
        [sys.executable, str(GSETUP), "--check"],
        capture_output=True,
        text=True,
    )
    text = (result.stdout + result.stderr).strip()
    if result.returncode != 0 or "AUTHENTICATED" not in text:
        raise RuntimeError(text or "Google Calendar is not authenticated")
    return text


def resolve_calendar(raw: Any) -> str:
    value = str(raw or "primary").strip()
    if value in CALENDAR_ALIASES:
        return CALENDAR_ALIASES[value]
    if "@" in value:
        return value
    raise CalendarInputError(
        f"Unknown calendar '{value}'. Use 冠葦行程/primary or 慈光暨附設機構/慈光."
    )


def normalize_weekday(raw: Any) -> int | None:
    if raw is None or str(raw).strip() == "":
        return None
    value = str(raw).strip().lower()
    value = re.sub(r"[()（）\s]", "", value)
    value = value.removeprefix("星期").removeprefix("週").removeprefix("周")
    if value not in WEEKDAYS:
        raise CalendarInputError(f"Unrecognized weekday: {raw}")
    return WEEKDAYS[value]


def resolve_date(raw: Any, weekday: Any = None, today: date | None = None) -> date:
    if raw is None:
        raise CalendarInputError("Missing date")
    today = today or date.today()
    source = str(raw).strip()

    if source == "今天":
        resolved = today
    elif source == "明天":
        resolved = today + timedelta(days=1)
    elif source == "後天":
        resolved = today + timedelta(days=2)
    else:
        next_week = re.fullmatch(r"下(?:週|周|星期)([一二三四五六日天])", source)
        if next_week:
            target_weekday = WEEKDAYS[next_week.group(1)]
            next_monday = today + timedelta(days=7 - today.weekday())
            resolved = next_monday + timedelta(days=target_weekday)
        else:
            value = source.replace("年", "-").replace("月", "-").replace("日", "")
            value = value.replace(".", "-").replace("/", "-")
            value = re.sub(r"\s+", "", value).strip("-")

            full = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", value)
            short = re.fullmatch(r"(\d{1,2})-(\d{1,2})", value)
            if full:
                resolved = date(int(full.group(1)), int(full.group(2)), int(full.group(3)))
            elif short:
                month, day = int(short.group(1)), int(short.group(2))
                resolved = date(today.year, month, day)
                if resolved < today:
                    resolved = date(today.year + 1, month, day)
            else:
                raise CalendarInputError(
                    f"Unrecognized date '{raw}'. Use YYYY-MM-DD, M/D, M月D日, 今天, 明天, 後天, or 下週X."
                )

    expected_weekday = normalize_weekday(weekday)
    if expected_weekday is not None and resolved.weekday() != expected_weekday:
        actual = "一二三四五六日"[resolved.weekday()]
        raise CalendarInputError(
            f"Weekday mismatch: {resolved.isoformat()} is 星期{actual}, not {weekday}. Ask the user before writing."
        )
    return resolved


def parse_clock(raw: Any, field: str) -> time:
    if raw is None:
        raise CalendarInputError(f"Missing {field}")
    value = str(raw).strip().replace("：", ":")
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", value)
    if not match:
        raise CalendarInputError(f"Invalid {field} '{raw}'. Use HH:MM.")
    hour, minute = int(match.group(1)), int(match.group(2))
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        raise CalendarInputError(f"Invalid {field} '{raw}'.")
    return time(hour, minute)


def normalize_events(payload: dict[str, Any]) -> tuple[str, str, list[NormalizedEvent]]:
    timezone_name = str(payload.get("timezone") or "Asia/Taipei")
    try:
        tz = ZoneInfo(timezone_name)
    except Exception as exc:
        raise CalendarInputError(f"Invalid timezone '{timezone_name}'") from exc

    calendar_id = resolve_calendar(payload.get("calendar"))
    default_date = payload.get("date")
    default_weekday = payload.get("weekday")
    raw_events = payload.get("events")
    if not isinstance(raw_events, list) or not raw_events:
        raise CalendarInputError("'events' must be a non-empty array")

    default_reminder_raw = payload.get("reminder_minutes", 120)
    try:
        default_reminder = int(default_reminder_raw) if default_reminder_raw is not None else None
    except (TypeError, ValueError) as exc:
        raise CalendarInputError("reminder_minutes must be a non-negative integer or null") from exc
    if default_reminder is not None and default_reminder < 0:
        raise CalendarInputError("reminder_minutes must be non-negative")

    normalized: list[NormalizedEvent] = []
    base_today = datetime.now(tz).date()
    for index, item in enumerate(raw_events, start=1):
        if not isinstance(item, dict):
            raise CalendarInputError(f"Event {index} must be an object")
        summary = str(item.get("summary") or item.get("title") or "").strip()
        if not summary:
            raise CalendarInputError(f"Event {index} is missing summary/title")
        event_date = resolve_date(
            item.get("date", default_date),
            item.get("weekday", default_weekday),
            today=base_today,
        )
        start_clock = parse_clock(item.get("start"), f"event {index} start")
        end_clock = parse_clock(item.get("end"), f"event {index} end")
        start_dt = datetime.combine(event_date, start_clock, tzinfo=tz)
        end_dt = datetime.combine(event_date, end_clock, tzinfo=tz)
        if end_dt <= start_dt:
            raise CalendarInputError(
                f"Event {index} end must be after start; overnight events require explicit handling."
            )
        reminder_raw = item.get("reminder_minutes", default_reminder)
        try:
            reminder_minutes = int(reminder_raw) if reminder_raw is not None else None
        except (TypeError, ValueError) as exc:
            raise CalendarInputError(
                f"Event {index} reminder_minutes must be a non-negative integer or null"
            ) from exc
        if reminder_minutes is not None and reminder_minutes < 0:
            raise CalendarInputError(f"Event {index} reminder_minutes must be non-negative")
        normalized.append(
            NormalizedEvent(
                summary=summary,
                start=start_dt,
                end=end_dt,
                location=str(item.get("location") or "").strip(),
                description=str(item.get("description") or "").strip(),
                reminder_minutes=reminder_minutes,
            )
        )

    unique: dict[tuple[str, str, str, str], NormalizedEvent] = {}
    for event in normalized:
        unique[event.key()] = event
    normalized = sorted(unique.values(), key=lambda e: (e.start, e.end, e.summary))
    return calendar_id, timezone_name, normalized


def parse_existing(raw: list[dict[str, Any]], tz: ZoneInfo) -> list[NormalizedEvent]:
    events: list[NormalizedEvent] = []
    for item in raw:
        start_raw, end_raw = item.get("start"), item.get("end")
        if not start_raw or not end_raw or "T" not in str(start_raw) or "T" not in str(end_raw):
            continue
        start = datetime.fromisoformat(str(start_raw).replace("Z", "+00:00")).astimezone(tz)
        end = datetime.fromisoformat(str(end_raw).replace("Z", "+00:00")).astimezone(tz)
        events.append(
            NormalizedEvent(
                summary=str(item.get("summary") or "").strip(),
                start=start,
                end=end,
                location=str(item.get("location") or "").strip(),
                description=str(item.get("description") or "").strip(),
            )
        )
    return events


def list_existing(calendar_id: str, events: list[NormalizedEvent], tz: ZoneInfo) -> list[NormalizedEvent]:
    first_day = min(e.start.date() for e in events)
    last_day = max(e.end.date() for e in events)
    time_min = datetime.combine(first_day, time.min, tzinfo=tz).isoformat()
    time_max = datetime.combine(last_day + timedelta(days=1), time.min, tzinfo=tz).isoformat()
    raw = run_json([
        "calendar", "list", "--start", time_min, "--end", time_max,
        "--max", "250", "--calendar", calendar_id,
    ])
    if not isinstance(raw, list):
        raise RuntimeError("Calendar list response was not an array")
    return parse_existing(raw, tz)


def overlaps(left: NormalizedEvent, right: NormalizedEvent) -> bool:
    return left.start < right.end and right.start < left.end


def find_conflicts(
    proposed: list[NormalizedEvent], existing: list[NormalizedEvent]
) -> tuple[list[NormalizedEvent], list[dict[str, Any]]]:
    existing_keys = {event.key() for event in existing}
    duplicates = [event for event in proposed if event.key() in existing_keys]
    conflicts: list[dict[str, Any]] = []

    for event in proposed:
        if event.key() in existing_keys:
            continue
        hits = [item.as_dict() for item in existing if overlaps(event, item)]
        if hits:
            conflicts.append({"proposed": event.as_dict(), "existing": hits})

    for index, event in enumerate(proposed):
        for other in proposed[index + 1:]:
            if overlaps(event, other):
                conflicts.append({
                    "proposed": event.as_dict(),
                    "existing": [other.as_dict()],
                    "kind": "overlap_inside_input",
                })
    return duplicates, conflicts


@lru_cache(maxsize=1)
def calendar_service():
    scripts_dir = str(GAPI.parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import google_api  # type: ignore

    return google_api.build_service("calendar", "v3")


def create_event(calendar_id: str, timezone_name: str, event: NormalizedEvent) -> dict[str, Any]:
    body: dict[str, Any] = {
        "summary": event.summary,
        "start": {"dateTime": event.start.isoformat(), "timeZone": timezone_name},
        "end": {"dateTime": event.end.isoformat(), "timeZone": timezone_name},
    }
    if event.location:
        body["location"] = event.location
    if event.description:
        body["description"] = event.description
    if event.reminder_minutes is None:
        body["reminders"] = {"useDefault": True}
    else:
        body["reminders"] = {
            "useDefault": False,
            "overrides": [{"method": "popup", "minutes": event.reminder_minutes}],
        }

    result = calendar_service().events().insert(
        calendarId=calendar_id, body=body
    ).execute()
    return {
        "status": "created",
        "id": result.get("id", ""),
        "summary": result.get("summary", ""),
        "htmlLink": result.get("htmlLink", ""),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate, deduplicate, create, and verify Google Calendar events from JSON."
    )
    parser.add_argument("--input", required=True, help="JSON file path, or - for stdin")
    parser.add_argument("--commit", action="store_true", help="Actually write events; default is dry-run")
    parser.add_argument(
        "--allow-conflicts", action="store_true",
        help="Allow overlap with existing events only when the user explicitly approved it",
    )
    args = parser.parse_args()

    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).expanduser().read_text()
        payload = json.loads(text)
        if not isinstance(payload, dict):
            raise CalendarInputError("Top-level JSON must be an object")
        calendar_id, timezone_name, events = normalize_events(payload)
        tz = ZoneInfo(timezone_name)
        auth_status = check_auth()
        existing = list_existing(calendar_id, events, tz)
        duplicates, conflicts = find_conflicts(events, existing)

        if conflicts and not args.allow_conflicts:
            emit({
                "status": "needs_confirmation",
                "reason": "calendar_conflict",
                "calendar": calendar_id,
                "timezone": timezone_name,
                "resolved_events": [e.as_dict() for e in events],
                "duplicates": [e.as_dict() for e in duplicates],
                "conflicts": conflicts,
                "next_step": "Ask the user whether to keep the overlapping events. Re-run with --allow-conflicts only after approval.",
            }, 3)

        duplicate_keys = {event.key() for event in duplicates}
        pending = [event for event in events if event.key() not in duplicate_keys]
        if not args.commit:
            emit({
                "status": "dry_run",
                "calendar": calendar_id,
                "timezone": timezone_name,
                "auth": auth_status,
                "resolved_events": [e.as_dict() for e in events],
                "would_create": [e.as_dict() for e in pending],
                "skipped_existing": [e.as_dict() for e in duplicates],
                "conflicts": conflicts,
                "next_step": "If the date, title, time, location, and calendar are correct, re-run with --commit.",
            })

        created: list[dict[str, Any]] = []
        for event in pending:
            created.append(create_event(calendar_id, timezone_name, event))

        verified_existing = list_existing(calendar_id, events, tz)
        verified_keys = {event.key() for event in verified_existing}
        missing = [event.as_dict() for event in events if event.key() not in verified_keys]
        if missing:
            emit({
                "status": "verification_failed",
                "calendar": calendar_id,
                "timezone": timezone_name,
                "created": created,
                "missing": missing,
            }, 4)

        emit({
            "status": "verified",
            "calendar": calendar_id,
            "timezone": timezone_name,
            "created": created,
            "skipped_existing": [e.as_dict() for e in duplicates],
            "verified_events": [e.as_dict() for e in events],
        })
    except (CalendarInputError, json.JSONDecodeError, OSError) as exc:
        emit({"status": "invalid_input", "error": str(exc)}, 2)
    except Exception as exc:
        emit({"status": "error", "error": str(exc)}, 1)


if __name__ == "__main__":
    main()
