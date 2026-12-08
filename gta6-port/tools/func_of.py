"""Find the function that contains an RVA, using the PE exception directory (.pdata).

Usage: python func_of.py <rva> [<rva> ...]
"""
import sys
import struct

EXE = r"F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"


def load():
    with open(EXE, "rb") as f:
        f.seek(0x3C)
        pe = struct.unpack("<I", f.read(4))[0]
        f.seek(pe + 0x6)
        ns = struct.unpack("<H", f.read(2))[0]
        f.seek(pe + 0x14)
        opt = struct.unpack("<H", f.read(2))[0]
        sec = pe + 0x18 + opt
        secs = []
        for _ in range(ns):
            f.seek(sec)
            name = f.read(8).rstrip(b"\x00").decode("latin1")
            vs, va, rs, ra = struct.unpack("<IIII", f.read(16))
            f.read(12)
            secs.append((name, va, vs, ra, rs))
            sec += 40
        return pe, secs


def rva_to_off(secs, rva):
    for name, va, vs, ra, rs in secs:
        if va <= rva < va + max(vs, rs):
            return ra + (rva - va)
    return None


def read(secs, rva, n):
    off = rva_to_off(secs, rva)
    with open(EXE, "rb") as f:
        f.seek(off)
        return f.read(n)


pe, secs = load()
pdata = [s for s in secs if s[0] == ".pdata"][0]
entries = read(secs, pdata[1], pdata[4])
n = len(entries) // 12
for arg in sys.argv[1:]:
    rva = int(arg, 0)
    lo, hi = 0, n - 1
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        beg, end, _ = struct.unpack_from("<III", entries, mid * 12)
        if beg <= rva < end:
            best = (beg, end)
            break
        if rva < beg:
            hi = mid - 1
        else:
            lo = mid + 1
    if best:
        print(f"{rva:#x} -> function {best[0]:#x}..{best[1]:#x}")
    else:
        print(f"{rva:#x} -> no .pdata entry")
