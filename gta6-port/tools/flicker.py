"""Measures how much the picture flickers.

Texture flicker is a small, random change from frame to frame in a place
that should be steady - a wall, the sky, the ground. Real motion is a
coherent shift; flicker is noise. So this takes many frames of the same
patch of picture and asks how much each one differs from the one before
it, and how much they differ from each other in a way no motion explains.

    py -3 flicker.py [title substring] [frames] [patch]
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
want = int(sys.argv[2]) if len(sys.argv) > 2 else 40
patch = sys.argv[3] if len(sys.argv) > 3 else "sky"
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
        Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    ).astype(np.int16)


# Where to look. The sky and the ground are the places a texture shows.
PATCHES = {
    "sky": (slice(60, 260), slice(300, 900)),
    "ground": (slice(820, 1000), slice(300, 900)),
    "wall": (slice(400, 700), slice(100, 500)),
    "centre": (slice(440, 640), slice(860, 1060)),
}

frames = []
for _ in range(want):
    frames.append(grab(target))
    time.sleep(0.05)

reg = PATCHES.get(patch, PATCHES["sky"])
print(f"patch '{patch}' at {reg[0].start}-{reg[0].stop} rows, {reg[1].start}-{reg[1].stop} cols")

stack = np.stack([f[reg] for f in frames])
# A per-pixel standard deviation over time: flicker is a high variance in
# a still picture; a still picture has almost none.
std = stack.std(axis=0).mean()
# The median absolute difference from one frame to the next.
diff = np.abs(np.diff(stack, axis=0)).mean()
print(f"per-pixel std over time   : {std:.2f}")
print(f"mean frame-to-frame change: {diff:.2f}")
print(f"max frame-to-frame change : {np.abs(np.diff(stack, axis=0)).max():.0f}")

# The same measure over a bigger area: how much of the picture is noisy.
whole = np.stack([f.astype(np.float32) for f in frames])
bigstd = whole.std(axis=0).mean()
print(f"whole picture std         : {bigstd:.2f}")

# A strip of the frames, so it can be looked at.
strip = np.concatenate([stack[i] for i in range(min(6, len(stack)))], axis=0)
Image.fromarray(np.clip(strip, 0, 255).astype(np.uint8)).save(
    f"flicker_{patch}.png"
)
print(f"wrote flicker_{patch}.png (the first six frames, stacked)")
