"""Presses every button in turn and reports what the title did.

The title is given a gamepad button and the runtime counts the presses, but
the title does not move. This presses each button in turn (with the game
window in the foreground) and says, for each: how much the screen changed,
what the HUD shows, and what the runtime's draw count is.

    py -3 sweep.py [title substring]
"""

import ctypes
import subprocess
import sys
import time
from ctypes import wintypes

import numpy as np
from PIL import Image

user32 = ctypes.windll.user32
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


gdi32 = ctypes.windll.gdi32

needle = sys.argv[1] if len(sys.argv) > 1 else "larp"
hwnd = None
for h, t in windows():
    if needle.lower() in t.lower():
        hwnd = h
        title = t
        break
if hwnd is None:
    sys.exit(f"no window matching {needle!r}")
print("window:", title)

# The title only reads the keyboard while it is the foreground app.
user32.SetForegroundWindow(hwnd)
time.sleep(0.5)
fg = user32.GetForegroundWindow()
print("foreground is the game:", fg == hwnd)

BUTTONS = {
    "ENTER (A)": 0x0D,
    "SPACE (X)": 0x20,
    "ESC (B)": 0x1B,
    "TAB (VIEW)": 0x09,
    "BACKSPACE (B)": 0x08,
    "P": 0x50,
    "E": 0x45,
    "F": 0x46,
}


def state():
    out = subprocess.run(
        ["py", "-3", "probe_hud.py"], capture_output=True, text=True, cwd="."
    ).stdout
    shown = [l for l in out.splitlines() if "shown:" in l]
    return shown[0].strip() if shown else "?"


def draws():
    log = r"F:\GTA6\Larp\Larp\logs\play.log.err"
    try:
        with open(log, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()[-40:]
    except OSError:
        return "?"
    for line in reversed(lines):
        if "draws/frame" in line:
            for part in line.split():
                if part.startswith("draws/frame"):
                    return part.split(",")[0]
    return "?"


for name, vk in BUTTONS.items():
    before = capture(hwnd)
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.25)
    user32.keybd_event(vk, 0, 2, 0)
    time.sleep(3.0)
    after = capture(hwnd)
    d = np.abs(after - before).max(axis=2)
    print(
        f"{name:<16} changed {(d > 8).mean() * 100:5.1f}%  max {d.max():3d}  "
        f"bright {int((after.max(axis=2) > 200).sum()):7d}  {draws():<16} {state()}"
    )
