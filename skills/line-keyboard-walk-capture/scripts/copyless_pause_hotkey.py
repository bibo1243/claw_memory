#!/usr/bin/env python3
"""Read or change CopyLess 2 recording with Option+Command+R."""

import argparse
import subprocess
import time

from Quartz import (
    CGEventCreateKeyboardEvent,
    CGEventPost,
    CGEventSetFlags,
    kCGEventFlagMaskAlternate,
    kCGEventFlagMaskCommand,
    kCGHIDEventTap,
)


DOMAIN = "net.maxbor.CopyLess"
PAUSED_KEY = "pasteboard.monitor.paused"
R_KEY_CODE = 15


def paused() -> bool:
    result = subprocess.run(
        ["defaults", "read", DOMAIN, PAUSED_KEY],
        capture_output=True,
        text=True,
        timeout=3,
    )
    return result.returncode == 0 and result.stdout.strip() == "1"


def set_paused(wanted: bool) -> int:
    if paused() is wanted:
        print("paused" if wanted else "recording")
        return 0

    flags = kCGEventFlagMaskAlternate | kCGEventFlagMaskCommand
    for is_down in (True, False):
        event = CGEventCreateKeyboardEvent(None, R_KEY_CODE, is_down)
        CGEventSetFlags(event, flags)
        CGEventPost(kCGHIDEventTap, event)
        time.sleep(0.04)

    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if paused() is wanted:
            print("paused" if wanted else "recording")
            return 0
        time.sleep(0.1)
    print("CopyLess 2 requested state was not confirmed")
    return 2


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("pause", "resume", "status"), nargs="?", default="pause")
    args = parser.parse_args()
    if args.action == "status":
        print("paused" if paused() else "recording")
        return 0
    return set_paused(args.action == "pause")


if __name__ == "__main__":
    raise SystemExit(main())
