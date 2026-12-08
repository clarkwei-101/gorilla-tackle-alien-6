"""Does the title's menu react to the arrow keys?

The game is on a screen of its own (the window caption names it). This
presses each direction and says how much the picture changed, so a
selection that moves is visible as a small, localised change - a whole
scene changing is the title's own animation, not the menu.

    py -3 nav.py [title substring]
"""

import ctypes
import subprocess
import sys
import time
from ctypes import wintypes

import numpy as np
from PIL import Image

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
user32.SetProcessDPIAware()

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", ctypes.c_uint32),
        ("biWidth", ctypes.c_int32),
        ("biHeight", ctypes.c_int32),
        ("biPlanes", ctypes.c_uint16),
        ("biBitCount", ctypes.c_uint16),
        ("biCompression", ctypes.c_uint32),
        ("biSizeImage", ctypes.c_uint32),
        ("biXPelsPerMeter", ctypes.c_int32),
        ("biYPelsPerMeter", ctypes.c_int32),
        ("biClrUsed", ctypes.c_uint32),
        ("biClrImportant", ctypes.c_uint32),
    ]


def find(needle):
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
    return found


def capture(hwnd):
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mem, bmp)
    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = w
    bi.biHeight = -h
    bi.biPlanes = 1
    bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    user32.PrintWindow(hwnd, mem, 2)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(hwnd, hdc)
    return np.asarray(
        Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    ).astype(np.int16)


needle = sys.argv[1] if len(sys.argv) > 1 else "larp"
ws = find(needle)
if not ws:
    sys.exit(f"no window matching {needle!r}")
hwnd, title = ws[0]
print("window:", title)

KEYS = {
    "LEFT": 0x25,
    "UP": 0x26,
    "RIGHT": 0x27,
    "DOWN": 0x28,
    "ENTER": 0x0D,
}

for name, vk in KEYS.items():
    before = capture(hwnd)
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.2)
    user32.keybd_event(vk, 0, 2, 0)
    time.sleep(2.5)
    after = capture(hwnd)
    d = np.abs(after - before).max(axis=2)
    changed = d > 8
    # where did it change? a menu highlight is a small area.
    ys, xs = np.nonzero(changed)
    box = (
        f"x {xs.min()}-{xs.max()} y {ys.min()}-{ys.max()}"
        if len(xs)
        else "nowhere"
    )
    print(
        f"{name:<7} changed {changed.mean() * 100:5.1f}%  max {d.max():3d}  {box}"
    )
