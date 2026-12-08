#!/usr/bin/env python3
"""
probe_state.py - live state probe for GTA6 running under the Larp runtime.

Larp maps the game's PE image into its OWN address space (the image is not a
real loaded DLL), so the game's globals live at
    <image_base> + <RVA>
inside the larp.exe process.  We find the image base by locating the PE in
the process' memory map, then read the globals Larp itself reads
(crates/larp-hle/src/vehicle.rs, crates/larp-hle/src/mousehook.rs).

Usage:
    python probe_state.py            one-shot snapshot
    python probe_state.py --watch    sample every second, print on change
    python probe_state.py --watch 5  ... for 5 minutes
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import os
import struct
import sys
import time

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# --- offsets from the Larp source (build v1.0.2.1) --------------------------
RVAS = {
    "UI_FRONTEND_ACTIVE": (0x09848C01, 1),
    "USER_PAUSE":         (0x0ABBE2E0, 1),
    "MENU_PAUSE":         (0x0ABBE2E1, 1),
    "SYS_PAUSE":          (0x07446278, 1),
    "LOCAL_PLAYER":       (0x0AB56E38, 8),
    "CAM_DOMINANT":       (0x098C14E8, 8),
    "CAM_GAMEPLAY":       (0x099FECE8, 8),
    "CAM_CINEMATIC":      (0x098C1470, 8),
    "CAM_CINEMATIC_ALT":  (0x098C1478, 8),
    "UI_HUD_MGR":         (0x0999ABD8, 8),
    "ENGINE_TIME_MS":     (0x0ABBEF40, 4),
}

TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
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
    for proc in __import__("subprocess").check_output(
        ["tasklist", "/fo", "csv", "/nh"], text=True, errors="replace"
    ).splitlines():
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
    h = kernel32.OpenProcess(0x0010 | 0x0400, False, pid)  # VM_READ | QUERY_INFO
    if not h:
        return None
    buf = (ctypes.c_ubyte * size)()
    got = ctypes.c_size_t()
    try:
        ok = kernel32.ReadProcessMemory(
            h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)
        )
        if not ok or got.value != size:
            return None
        return bytes(buf)
    finally:
        kernel32.CloseHandle(h)


def find_image_base(pid):
    """The game's PE is mapped by Larp at its preferred base unless it is
    taken; the log says which:  'mapped at 0x... (preferred 0x140000000)'."""
    import re
    log = os.environ.get(
        "GTA6_PLAY_LOG", r"F:\GTA6\Larp\Larp\logs\play.log"
    )
    try:
        with open(log, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = re.search(r"mapped at\s+(0x[0-9a-fA-F]+)\s+\(preferred", line)
                if m:
                    return int(m.group(1), 16), "larp log"
    except OSError:
        pass
    for name, base in module_list(pid):
        if "b99f876b74d4a77f" in name.lower():
            return base, name
    return None, None


def snapshot(pid):
    base, modname = find_image_base(pid)
    if base is None:
        return None
    vals = {}
    for name, (rva, size) in RVAS.items():
        raw = read_mem(pid, base + rva, size)
        if raw is None:
            vals[name] = None
        elif size == 1:
            vals[name] = raw[0]
        elif size == 4:
            vals[name] = struct.unpack("<I", raw)[0]
        else:
            vals[name] = struct.unpack("<Q", raw)[0]
    return base, modname, vals


def verdict(v):
    fe = v.get("UI_FRONTEND_ACTIVE")
    lp = v.get("LOCAL_PLAYER")
    dom = v.get("CAM_DOMINANT")
    gp = v.get("CAM_GAMEPLAY")
    cin = v.get("CAM_CINEMATIC")
    lines = []
    if fe is None:
        lines.append("  (could not read - process gone?)")
        return lines
    lines.append("  FRONT END      : %s" % ("ACTIVE (menu owns the game)" if fe else "inactive"))
    paused = any(v.get(k) for k in ("USER_PAUSE", "MENU_PAUSE", "SYS_PAUSE"))
    lines.append("  PAUSED         : %s" % ("YES (%s)" % ", ".join(
        k for k in ("USER_PAUSE", "MENU_PAUSE", "SYS_PAUSE") if v.get(k)) if paused else "no"))
    lines.append("  LOCAL PLAYER   : %s" % ("0x%X" % lp if lp else "NONE (no player!)"))
    if dom and gp:
        lines.append("  CAMERA         : dominant=0x%X gameplay=0x%X -> %s" % (
            dom, gp, "GAMEPLAY" if dom == gp else "NON-GAMEPLAY"))
    if dom and cin:
        lines.append("  CINEMATIC CAM  : 0x%X %s" % (cin, "(dominant!)" if cin == dom else ""))
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--watch", nargs="?", const=0, type=float, default=None,
                    help="sample every second (optionally for N minutes)")
    ap.add_argument("--interval", type=float, default=1.0)
    a = ap.parse_args()

    pid = find_larp_pid()
    if pid is None:
        print("larp.exe is not running.")
        sys.exit(1)
    print("larp.exe pid = %d" % pid)

    if a.watch is None:
        s = snapshot(pid)
        if s is None:
            print("could not snapshot (image base not found)")
            sys.exit(1)
        base, modname, v = s
        print("image base = 0x%X  (%s)" % (base, modname))
        for k in RVAS:
            print("  %-22s = %s" % (k, "0x%X" % v[k] if isinstance(v[k], int) else v[k]))
        print("\nVERDICT:")
        for line in verdict(v):
            print(line)
        return

    deadline = time.time() + a.watch * 60 if a.watch else None
    prev = None
    t0 = time.time()
    while True:
        s = snapshot(pid)
        if s is None:
            print("[%6.1fs] larp.exe gone" % (time.time() - t0))
            break
        base, modname, v = s
        key = tuple(sorted(v.items()))
        if key != prev:
            print("[%6.1fs] base=0x%X" % (time.time() - t0, base))
            for k in RVAS:
                print("    %-22s = %s" % (k, "0x%X" % v[k] if isinstance(v[k], int) else v[k]))
            for line in verdict(v):
                print(line)
            print("-" * 60)
            prev = key
        if deadline and time.time() > deadline:
            break
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
