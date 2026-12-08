"""What the player actually sees: the frame rate of the picture on screen.

The runtime's own line counts the frames the title makes. With frame
generation on, the picture on screen moves twice as often as that line
says, so the line is not the answer. This counts the changes of the
picture on the desktop itself: how many times a region of the screen
changes in a second is the frame rate the eye sees.

    py -3 seen.py [title substring] [seconds]
"""

import ctypes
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


needle = sys.argv[1] if len(sys.argv) > 1 else "larp"
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
target = None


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


def grab(hwnd):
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
        Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("L")
    ).astype(np.int16)


# A patch in the middle of the picture: it moves with the world.
reg = (slice(400, 700), slice(700, 1200))
changes = 0
samples = 0
prev = grab(target)[reg]
t0 = time.time()
while time.time() - t0 < seconds:
    cur = grab(target)[reg]
    if np.abs(cur - prev).max() > 6:
        changes += 1
    prev = cur
    samples += 1
elapsed = time.time() - t0
print(f"window changed {changes} times in {elapsed:.1f}s over {samples} samples")
print(f"=> the picture on screen moves about {changes / elapsed:.0f} times a second")
