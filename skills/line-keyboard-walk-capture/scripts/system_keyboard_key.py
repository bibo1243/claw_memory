#!/usr/bin/env python3
"""Send one approved LINE-walk key through macOS Accessibility keyboard events."""

import subprocess
import sys


KEY_CODES = {
    "a": 0,
    "c": 8,
    "r": 15,
    "enter": 36,
    "tab": 48,
    "down": 125,
}
MODIFIERS = {
    "alt": "option down",
    "cmd": "command down",
    "shift": "shift down",
}
ALLOWED = {
    "enter",
    "tab",
    "cmd+a",
    "cmd+c",
    "shift+tab",
    "down",
    "alt+cmd+r",
}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in ALLOWED:
        return 2
    parts = sys.argv[1].split("+")
    key = parts[-1]
    modifiers = ", ".join(MODIFIERS[modifier] for modifier in parts[:-1])
    using = f" using {{{modifiers}}}" if modifiers else ""
    source = f'tell application "System Events" to key code {KEY_CODES[key]}{using}'
    completed = subprocess.run(["/usr/bin/osascript", "-e", source], capture_output=True, text=True)
    if completed.returncode != 0:
        sys.stderr.write(completed.stderr)
        return completed.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
