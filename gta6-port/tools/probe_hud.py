#!/usr/bin/env python3
"""probe_hud.py - which HUD components the title shows right now.

The runtime's own mousehook.rs reads the HUD manager's sorted table the same
way (crates/larp-hle/src/mousehook.rs, `hud_table` / `hud_comp_visible`), so
what this prints is what the runtime sees.

Usage:  py -3 probe_hud.py
"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

UI_HUD_MGR = 0x0999ABD8
HUD_STD_STATE_VFN = 0x04DF8430
TH32CS_SNAPMODULE = 0x00000008
INVALID_HANDLE_VALUE = wt.HANDLE(-1).value


class MODULEENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("th32ModuleID", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("GlblcntUsage", wt.DWORD),
        ("ProccntUsage", wt.DWORD),
        ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
        ("modBaseSize", wt.DWORD),
        ("hModule", wt.HMODULE),
        ("szModule", wt.WCHAR * 256),
        ("szExePath", wt.WCHAR * 260),
    ]


def find_larp_pid():
    import subprocess
    out = subprocess.check_output(
        ["tasklist", "/fo", "csv", "/nh"], text=True, errors="replace"
    )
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

    raw = read_mem(pid, base + UI_HUD_MGR, 8)
    if raw is None:
        print("cannot read the HUD manager")
        sys.exit(1)
    mgr = struct.unpack("<Q", raw)[0]
    print("HUD manager     = 0x%X" % mgr)
    if mgr == 0:
        print("  (no HUD manager: the title has no HUD at all)")
        return

    raw = read_mem(pid, mgr + 0x20, 8)
    entries = struct.unpack("<Q", raw)[0] if raw else 0
    raw = read_mem(pid, mgr + 0x28, 2)
    count = struct.unpack("<H", raw)[0] if raw else 0
    print("HUD table       = 0x%X   count = %d" % (entries, count))
    if not entries or not (1 <= count <= 4096):
        print("  (no HUD table)")
        return

    shown = []
    for i in range(count):
        raw = read_mem(pid, entries + i * 16, 16)
        if raw is None:
            continue
        h = struct.unpack("<I", raw[0:4])[0]
        comp = struct.unpack("<Q", raw[8:16])[0]
        vtbl = struct.unpack("<Q", read_mem(pid, comp, 8) or b"\0" * 8)[0] if comp else 0
        std = vtbl and (read_mem(pid, vtbl + 0x28, 8) or b"\0" * 8)
        is_std = bool(std) and struct.unpack("<Q", std)[0] == base + HUD_STD_STATE_VFN
        # Exactly the runtime's own reads (mousehook.rs, hud_comp_visible):
        #   vis   = u32 at comp+0x34
        #   w     = u16 at comp+0x38
        #   kind  = u8  at comp+0x3a
        vis_raw = read_mem(pid, comp + 0x34, 4) or b"\0" * 4
        vis = struct.unpack("<I", vis_raw)[0]
        w_raw = read_mem(pid, comp + 0x38, 2) or b"\0" * 2
        w = struct.unpack("<H", w_raw)[0]
        kind_raw = read_mem(pid, comp + 0x3A, 1) or b"\0"
        kind = kind_raw[0]
        visible = is_std and kind == 2 and w == 0 and ((vis & 2) != 0 or (vis & 1) == 0)
        shown.append((h, comp, vis, is_std, kind, w, visible))

    print("\nall HUD table entries: %d" % len(shown))
    for h, comp, vis, is_std, kind, w, visible in shown:
        print("  hash=0x%08X vis=0x%08X %s kind=%d w=%d  %s"
              % (h, vis, "STD" if is_std else "---", kind, w,
                 "** SHOWN **" if visible else ""))
    std_shown = [s for s in shown if s[6]]
    print("\nstandard components shown: %d of %d" % (len(std_shown), len(shown)))
    print("VERDICT: %s" % ("the gameplay HUD is up" if std_shown
                              else "NO gameplay HUD is up (a cinematic / splash)"))


if __name__ == "__main__":
    main()
