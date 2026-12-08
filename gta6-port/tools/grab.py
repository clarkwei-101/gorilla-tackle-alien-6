"""Screenshots the desktop at its native resolution and saves crops.

The desktop capture the agent's screenshot tool gives is downscaled to
1456x840; the game's own text (the prompt it is waiting on) is too small
in it to read. This grabs the framebuffer at the desktop's real size and
saves the crops asked for.

    py -3 grab.py <out.png> [x1 y1 x2 y2 ...]
"""

import ctypes
import sys

from PIL import Image

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

user32.SetProcessDPIAware()

W = user32.GetSystemMetrics(0)
H = user32.GetSystemMetrics(1)

hdc = user32.GetDC(0)
mem = gdi32.CreateCompatibleDC(hdc)
bmp = gdi32.CreateCompatibleBitmap(hdc, W, H)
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
bi.biWidth = W
bi.biHeight = -H  # top-down
bi.biPlanes = 1
bi.biBitCount = 32
bi.biCompression = 0

buf = ctypes.create_string_buffer(W * H * 4)
gdi32.BitBlt(mem, 0, 0, W, H, hdc, 0, 0, 0x00CC0020)
gdi32.GetDIBits(mem, bmp, 0, H, buf, ctypes.byref(bi), 0)

gdi32.DeleteObject(bmp)
gdi32.DeleteDC(mem)
user32.ReleaseDC(0, hdc)

img = Image.frombuffer("RGBA", (W, H), buf, "raw", "BGRA", 0, 1).convert("RGB")
print(f"desktop {W}x{H}")

out = sys.argv[1] if len(sys.argv) > 1 else "grab.png"
img.save(out)
print("saved", out)

args = sys.argv[2:]
for i in range(0, len(args), 4):
    x1, y1, x2, y2 = (int(v) for v in args[i : i + 4])
    name = out.replace(".png", f"_crop{i//4}.png")
    img.crop((x1, y1, x2, y2)).save(name)
    print("saved", name, (x2 - x1, y2 - y1))
