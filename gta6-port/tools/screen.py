"""Which screen is the title on? The window's caption says.

The title puts the name of the screen it is on in its window's caption
("Americas", "Loading", ...). The runtime appends its own frame line to
it. So the caption is the title's own name for where it is, and it changes
when a key takes the title somewhere else.

This presses a key, waits, and prints the caption before and after, so a
key that moves the title to another screen is visible as a caption change.

    py -3 screen.py [title substring]
"""

import ctypes
import sys
import time
from ctypes import wintypes

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

needle = sys.argv[1] if len(sys.argv) > 1 else "larp"
found = []


def cb(hwnd, lparam):
    if user32.IsWindowVisible(hwnd):
        n = user32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if needle.lower() in buf.value.lower():
                found.append((hwnd, buf.value))
    return True


user32.EnumWindows(WNDENUMPROC(cb), 0)
if not found:
    sys.exit(f"no window matching {needle!r}")
hwnd, caption = found[0]


def read():
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def screen_name(text):
    # The title's own part is before the runtime's " | larp ..." suffix.
    return text.split(" | larp")[0]


print("window:", caption)
print("screen:", screen_name(caption))

KEYS = {
    "ENTER": 0x0D,
    "SPACE": 0x20,
    "M": 0x4D,
    "ESC": 0x1B,
    "P": 0x50,
    "E": 0x45,
    "F": 0x46,
    "TAB": 0x09,
    "LEFT": 0x25,
    "RIGHT": 0x27,
    "UP": 0x26,
    "DOWN": 0x28,
    "ESCAPE": 0x1B,
    "F1": 0x70,
    "F2": 0x71,
}

for name, vk in KEYS.items():
    before = screen_name(read())
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.2)
    user32.keybd_event(vk, 0, 2, 0)
    time.sleep(2.5)
    after = screen_name(read())
    mark = "  <<< CHANGED" if after != before else ""
    print(f"{name:<8} {before!r:<30} -> {after!r}{mark}")
