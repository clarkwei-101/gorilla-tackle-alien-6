#!/usr/bin/env python3
"""probe_cine.py - which camera director is rendering right now.

The runtime reads the same things in
crates/larp-hle/src/vehicle.rs (`cinematic_camera_active_in`,
`director_rendering`):

  CAM_GAMEPLAY_DIRECTOR  = 0x099FECE8
  CAM_CINEMATIC_DIRECTOR = 0x098C1470
  CAM_CINEMATIC_ALT     = 0x098C1478
  CAM_DOMINANT_DIRECTOR  = 0x098C14E8

  m_RenderState  = u32 at dir+0x258  (0=rendering, 1=in, 2=out, 3=not rendering)
  m_Paused       = u8  at dir+0x25E

A director renders when it is the dominant one, or when it is not paused and
its render state is under 3.

Usage:  py -3 probe_cine.py
"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

CAM_GAMEPLAY = 0x099FECE8
CAM_CINEMATIC = 0x098C1470
CAM_CINEMATIC_ALT = 0x098C1478
CAM_DOMINANT = 0x098C14E8

RENDER_STATE_OFF = 0x258
PAUSED_OFF = 0x25E

TH32CS_SNAPMODULE = 0x00000008
INVALID_HANDLE_VALUE = wt.HANDLE(-1).value


class MODULEENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD),
        ("th32ProcessID", wt.DWORD), ("GlblcntUsage", wt.DWORD),
        ("ProccntUsage", wt.DWORD),
        ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
        ("modBaseSize", wt.DWORD), ("hModule", wt.HMODULE),
        ("szModule", wt.WCHAR * 256), ("szExePath", wt.WCHAR * 260),
    ]


def find_larp_pid():
    import subprocess
    out = subprocess.check_output(["tasklist", "/fo", "csv", "/nh"], text=True, errors="replace")
    for proc in out.splitlines():
        parts = [p.strip('"') for p in proc.split('","')]
        if parts and parts[0].lower() == "larp.exe":
            return int(parts[1])
    return None


def module_list(pid):
    kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, pid)
    if snap == INVALID_HANDLE_VALUE:
        return []
    out = []
    me = MODULEENTRY32()
    me.dwSize = ctypes.sizeof(MODULEENTRY32)
    try:
        if kernel32.Module32FirstW(snap, ctypes.byref(me)):
            while True:
                out.append((me.szModule, ctypes.cast(me.modBaseAddr, ctypes.c_void_p).value or 0))
                me = MODULEENTRY32()
                me.dwSize = ctypes.sizeof(MODULEENTRY32)
                if not kernel32.Module32NextW(snap, ctypes.byref(me)):
                    break
    finally:
        kernel32.CloseHandle(snap)
    return out


def read_mem(pid, addr, size):
    kernel32.OpenProcess.restype = wt.HANDLE
    h = kernel32.OpenProcess(0x0010 | 0x0400, False, pid)
    if not h:
        return None
    buf = (ctypes.c_ubyte * size)()
    got = ctypes.c_size_t()
    try:
        ok = kernel32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got))
        if not ok or got.value != size:
            return None
        return bytes(buf)
    finally:
        kernel32.CloseHandle(h)


def find_image_base(pid):
    import re
    try:
        with open(r"F:\GTA6\Larp\Larp\logs\play.log", "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = re.search(r"mapped at\s+(0x[0-9a-fA-F]+)\s+\(preferred", line)
                if m:
                    return int(m.group(1), 16)
    except OSError:
        pass
    for name, base in module_list(pid):
        if "b99f876b74d4a77f" in name.lower():
            return base
    return None


def u64(pid, addr):
    raw = read_mem(pid, addr, 8)
    return struct.unpack("<Q", raw)[0] if raw else 0


def u32(pid, addr):
    raw = read_mem(pid, addr, 4)
    return struct.unpack("<I", raw)[0] if raw else 0


def u8(pid, addr):
    raw = read_mem(pid, addr, 1)
    return raw[0] if raw else 0


def main():
    pid = find_larp_pid()
    if pid is None:
        print("larp.exe is not running.")
        sys.exit(1)
    base = find_image_base(pid)
    if base is None:
        print("image base not found")
        sys.exit(1)
    print("larp.exe pid = %d   image base = 0x%X" % (pid, base))

    gameplay = u64(pid, base + CAM_GAMEPLAY)
    cin_a = u64(pid, base + CAM_CINEMATIC)
    cin_b = u64(pid, base + CAM_CINEMATIC_ALT)
    dominant = u64(pid, base + CAM_DOMINANT)

    def state(dir_ptr):
        if not dir_ptr:
            return "null"
        return "render_state=%d paused=%d" % (
            u32(pid, dir_ptr + RENDER_STATE_OFF),
            u8(pid, dir_ptr + PAUSED_OFF),
        )

    print("\n  gameplay    = 0x%X  %s" % (gameplay, state(gameplay)))
    print("  cinematic A = 0x%X  %s" % (cin_a, state(cin_a)))
    print("  cinematic B = 0x%X  %s" % (cin_b, state(cin_b)))
    print("  dominant    = 0x%X  %s" % (dominant, state(dominant)))

    def rendering(d):
        if not d:
            return False
        if d == dominant:
            return True
        return u8(pid, d + PAUSED_OFF) == 0 and u32(pid, d + RENDER_STATE_OFF) < 3

    a = rendering(cin_a)
    b = rendering(cin_b)
    if a:
        which = "cinematic_1470"
    elif b:
        which = "cinematic_1478"
    elif dominant and gameplay and dominant != gameplay:
        which = "non_gameplay"
    else:
        which = "gameplay"
    print("\n  VERDICT: the title is in %s" % which)
    if which != "gameplay":
        print("  => playable() MUST be false here (a cinematic is not play)")


if __name__ == "__main__":
    main()
