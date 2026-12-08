"""Gives the game window the keyboard focus and reports it.

The title reads the keyboard only while its own window is the foreground
app. A key pressed into another window never reaches it, and the runtime
counts no key at all - which is the difference between "the title ignored
the key" and "the key never arrived".

    py -3 focus.py [title substring]
"""

import ctypes
import sys
import time
from ctypes import wintypes

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

needle = sys.argv[1] if len(sys.argv) > 1 else "larp"

target = None
for h in []:
    pass


def cb(hwnd, lparam):
    global target
    if user32.IsWindowVisible(hwnd):
        n = user32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if needle.lower() in buf.value.lower():
                target = hwnd
    return True


user32.EnumWindows(WNDENUMPROC(cb), 0)

if target is None:
    sys.exit(f"no window matching {needle!r}")

r = wintypes.RECT()
user32.GetWindowRect(target, ctypes.byref(r))
cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
print(f"game window at {r.left},{r.top} {r.right}x{r.bottom}")

# A click inside it: this is what makes Windows give it the foreground.
user32.SetCursorPos(cx, cy)
time.sleep(0.3)
user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
time.sleep(0.08)
user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
time.sleep(1.0)

fg = user32.GetForegroundWindow()
n = user32.GetWindowTextLengthW(fg)
buf = ctypes.create_unicode_buffer(n + 1)
user32.GetWindowTextW(fg, buf, n + 1)
print("foreground handle :", hex(fg))
print("foreground is game :", fg == target)
print("foreground title   :", repr(buf.value))
