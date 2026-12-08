"""探测本机 D3D12 设备能不能建起来 (以及枚举 DXGI 适配器)。

用法: python d3d12probe.py
"""
import ctypes
import ctypes.wintypes as w


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class Desc(ctypes.Structure):
    _fields_ = [
        ("Description", w.WCHAR * 256),
        ("VendorId", w.DWORD),
        ("DeviceId", w.DWORD),
        ("SubSysId", w.DWORD),
        ("Revision", w.DWORD),
        ("DedicatedVideoMemory", ctypes.c_size_t),
        ("DedicatedSystemMemory", ctypes.c_size_t),
        ("SharedSystemMemory", ctypes.c_size_t),
        ("AdapterLuid", ctypes.c_ulonglong),
        ("Flags", w.DWORD),
    ]


dxgi = ctypes.WinDLL("dxgi")
d3d12 = ctypes.WinDLL("d3d12")
dxgi.CreateDXGIFactory2.argtypes = [ctypes.c_uint, ctypes.c_void_p]
dxgi.CreateDXGIFactory2.restype = ctypes.c_long
d3d12.D3D12CreateDevice.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.c_void_p,
]
d3d12.D3D12CreateDevice.restype = ctypes.c_long

factory = ctypes.c_void_p()
hr = dxgi.CreateDXGIFactory2(0, ctypes.byref(factory))
print("CreateDXGIFactory2 -> 0x%08x  factory=%s" % (hr & 0xFFFFFFFF, bool(factory)))
if hr != 0 or not factory:
    raise SystemExit(1)

vtbl = ctypes.cast(factory, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents

adapters = []
i = 0
while True:
    p = ctypes.c_void_p()
    if vtbl[12](factory, i, ctypes.byref(p)) != 0:
        break
    vt2 = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    d = Desc()
    vt2[3](p, ctypes.byref(d))
    software = bool(d.Flags & 2)
    adapters.append((d.Description, p, software))
    print(
        "  #%d %-42s flags=0x%x vram=%dMB%s"
        % (i, d.Description, d.Flags, d.DedicatedVideoMemory // 1024 // 1024,
           "  (SOFTWARE)" if software else "")
    )
    i += 1

print()
for name, p, software in adapters:
    if software:
        continue
    for label, fl in (("12_0", 0xC000), ("11_0", 0xB000), ("10_0", 0xA000)):
        dev = ctypes.c_void_p()
        r = d3d12.D3D12CreateDevice(p, fl, ctypes.byref(dev))
        print("  CreateDevice(%s, %s) -> 0x%08x" % (name, label, r & 0xFFFFFFFF))
        if r == 0:
            break
    print()

dev = ctypes.c_void_p()
r = d3d12.D3D12CreateDevice(None, 0xC000, ctypes.byref(dev))
print("  CreateDevice(default, 12_0) -> 0x%08x" % (r & 0xFFFFFFFF))
