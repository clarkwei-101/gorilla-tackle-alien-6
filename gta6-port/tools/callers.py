#!/usr/bin/env python
"""callers.py <image.dll> <target_rva> [target_rva ...]
找出所有 call <target_rva> 的位置 (RVA)。"""
import sys
import struct


def sections(path):
    with open(path, "rb") as f:
        d = f.read()
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    coff = pe + 4
    nsec = struct.unpack_from("<H", d, coff + 2)[0]
    optsz = struct.unpack_from("<H", d, coff + 16)[0]
    opt = coff + 20
    secs = []
    sec = opt + optsz
    for i in range(nsec):
        off = sec + i * 40
        name = d[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", d, off + 8)
        secs.append((name, va, vsz, rp, rsz))
    return d, secs


def rva_to_off(secs, rva):
    for name, va, vsz, rp, rsz in secs:
        if va <= rva < va + max(vsz, rsz):
            return rva - va + rp
    return None


def main():
    path = sys.argv[1]
    targets = {int(a, 0) for a in sys.argv[2:]}
    d, secs = sections(path)
    for name, va, vsz, rp, rsz in secs:
        if not (name == ".text"):
            continue
        end = rp + rsz
        for r in range(rp, end - 5):
            if d[r] == 0xE8:
                disp = struct.unpack_from("<i", d, r + 1)[0]
                src_rva = va + (r - rp)
                dst_rva = (src_rva + 5 + disp) & 0xFFFFFFFF
                if dst_rva in targets:
                    print(f"call 0x{dst_rva:X}  @ RVA 0x{src_rva:X}")


if __name__ == "__main__":
    main()
