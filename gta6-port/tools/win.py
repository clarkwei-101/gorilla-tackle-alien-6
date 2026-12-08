"""Captures one window by its title, with PrintWindow.

The desktop capture shows what is on top of the desktop, which is not
necessarily the game (another window, a screensaver, a black flash). The
game's own window is printed instead, so the picture is the game's.

    py -3 win.py <title substring> <out.png>
"""

import ctypes
import sys
from ctypes import wintypes

from PIL import Image

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

user32.SetProcessDPIAware()

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

found = []


def cb(hwnd, lparam):
    if not user32.IsWindowVisible(hwnd):
        return True
    n = user32.GetWindowTextLengthW(hwnd)
    if n == 0:
        return True
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    title = buf.value
    if title.strip():
        found.append((hwnd, title))
    return True


user32.EnumWindows(WNDENUMPROC(cb), 0)

print("visible windows:")
for hwnd, title in found:
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    print(f"  {hwnd:#x} {r.right-r.left}x{r.bottom-r.top} at ({r.left},{r.top})  {title!r}")

if len(sys.argv) < 3:
    sys.exit("usage: win.py <title substring> <out.png>")

needle = sys.argv[1].lower()
out = sys.argv[2]

target = None
for hwnd, title in found:
    if needle in title.lower():
        target = (hwnd, title)
        break

if target is None:
    sys.exit(f"no window with {needle!r} in its title")

hwnd, title = target
print(f"\ncapturing {title!r}")

r = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(r))
w, h = r.right - r.left, r.bottom - r.top

hdc = user32.GetWindowDC(hwnd)
mem = gdi32.CreateCompatibleDC(hdc)
bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
gdi32.SelectObject(mem, bmp)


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


bi = BITMAPINFOHEADER()
bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
bi.biWidth = w
bi.biHeight = -h
bi.biPlanes = 1
bi.biBitCount = 32
bi.biCompression = 0

buf = ctypes.create_string_buffer(w * h * 4)
# PW_RENDERFULLCONTENT = 2
ok = user32.PrintWindow(hwnd, mem, 2)
print("PrintWindow ->", ok)

gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)

gdi32.DeleteObject(bmp)
gdi32.DeleteDC(mem)
user32.ReleaseDC(hwnd, hdc)

img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
img.save(out)
print(f"saved {out} {img.size}")
