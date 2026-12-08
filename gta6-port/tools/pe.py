#!/usr/bin/env python
"""pe.py <image.dll>  —— 打印 PE 节表 (VirtualAddress / VirtualSize / PointerToRawData / SizeOfRawData)
以及 ImageBase。"""
import sys
import struct


def main():
    path = sys.argv[1]
    with open(path, "rb") as f:
        d = f.read()
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    assert d[pe:pe + 4] == b"PE\0\0", "not a PE"
    coff = pe + 4
    nsec = struct.unpack_from("<H", d, coff + 2)[0]
    optsz = struct.unpack_from("<H", d, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", d, opt)[0]
    pe32p = magic == 0x20B
    imagebase = struct.unpack_from("<Q" if pe32p else "<I", d, opt + 24)[0]
    print(f"PE32{'+' if pe32p else ''}  ImageBase = 0x{imagebase:X}")
    print(f"{'name':10} {'VirtAddr':>10} {'VirtSize':>10} {'RawPtr':>10} {'RawSize':>10}")
    sec = opt + optsz
    sections = []
    for i in range(nsec):
        off = sec + i * 40
        name = d[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", d, off + 8)
        sections.append((name, va, vsz, rp, rsz))
        print(f"{name:10} 0x{va:08X} 0x{vsz:08X} 0x{rp:08X} 0x{rsz:08X}")


if __name__ == "__main__":
    main()
