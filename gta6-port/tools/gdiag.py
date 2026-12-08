"""Diagnostic: what is the game window actually showing?

Captures the game window (by title) twice, a second apart, and says:

  - how much of it changes (a still key-art frame changes nothing; a
    running scene changes a lot),
  - how many distinct colours it has,
  - how much bright detail sits in the corners (a HUD lives there).

    py -3 gdiag.py <title substring> [out_prefix]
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


def windows():
    out = []

    def cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                out.append((hwnd, buf.value))
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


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
prefix = sys.argv[2] if len(sys.argv) > 2 else "gdiag"

hwnd = None
for h, t in windows():
    if needle.lower() in t.lower():
        hwnd = h
        print("window:", t)
        break
if hwnd is None:
    sys.exit(f"no window matching {needle!r}")

a = capture(hwnd)
Image.fromarray(a.astype(np.uint8)).save(f"{prefix}_a.png")
time.sleep(1.2)
b = capture(hwnd)
Image.fromarray(b.astype(np.uint8)).save(f"{prefix}_b.png")

d = np.abs(a - b).max(axis=2)
print(f"size             {a.shape[1]}x{a.shape[0]}")
print(f"mean brightness  {a.mean():.1f}")
print(f"changed pixels   {(d > 8).mean() * 100:.1f}%  (max diff {d.max()})")
print(f"distinct colours {len(np.unique(a.reshape(-1, 3), axis=0))}")

for name, reg in {
    "bottom-left": a[-260:, :500],
    "bottom-right": a[-260:, -500:],
    "top-left": a[:160, :500],
    "top-right": a[:160, -500:],
    "centre": a[a.shape[0] // 2 - 200 : a.shape[0] // 2 + 200, a.shape[1] // 2 - 300 : a.shape[1] // 2 + 300],
}.items():
    print(f"  bright in {name:<13} {(reg.max(axis=2) > 200).sum():7d}")
