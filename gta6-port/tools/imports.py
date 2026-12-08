"""The imports of a PE file: which DLL, which symbol.

    py -3 imports.py <path.exe> [dll filter]
"""

import struct
import sys


def read(path):
    with open(path, "rb") as f:
        return f.read()


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


def main(path, needle=""):
    b = read(path)
    if b[:2] != b"MZ":
        sys.exit("not a PE")
    pe = u32(b, 0x3C)
    assert b[pe : pe + 4] == b"PE\0\0", "bad PE signature"
    machine = u16(b, pe + 4)
    nsec = u16(b, pe + 6)
    optsz = u16(b, pe + 20)
    opt = pe + 24
    magic = u16(b, opt)
    pe32plus = magic == 0x20B
    image_base = u64(b, opt + 24) if pe32plus else u32(b, opt + 28)
    dd_off = opt + (112 if pe32plus else 96)
    n_dd = u32(b, opt + (108 if pe32plus else 92))
    secs = []
    sec_off = opt + optsz
    for i in range(nsec):
        o = sec_off + i * 40
        name = b[o : o + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rsize, raddr = (
            u32(b, o + 8),
            u32(b, o + 12),
            u32(b, o + 16),
            u32(b, o + 20),
        )
        secs.append((name, vaddr, vsize, raddr, rsize))

    def rva2off(rva):
        for name, vaddr, vsize, raddr, rsize in secs:
            if vaddr <= rva < vaddr + max(vsize, rsize):
                return raddr + (rva - vaddr)
        return None

    print(f"{path}")
    print(f"  machine {machine:#x}  sections {nsec}  image base {image_base:#x}")

    # The import directory is data directory 1.
    if n_dd < 2:
        print("  no import directory")
        return
    imp_rva = u32(b, dd_off + 8)
    imp_size = u32(b, dd_off + 12)
    off = rva2off(imp_rva)
    if off is None:
        print("  import directory is not in a section")
        return

    i = 0
    while True:
        o = off + i * 20
        name_rva = u32(b, o + 12)
        first = u32(b, o)
        if name_rva == 0 and first == 0:
            break
        noff = rva2off(name_rva)
        dll = b[noff : b.index(b"\0", noff)].decode("ascii", "replace") if noff else "?"
        if needle.lower() in dll.lower():
            print(f"\n  DLL {dll}")
            t = rva2off(first)
            if t is None:
                continue
            j = 0
            while True:
                e = t + j * 8
                oft = u64(b, e) if pe32plus else u32(b, e)
                ft = u64(b, e + 4) if pe32plus else u32(b, e + 4)
                if oft == 0 and ft == 0:
                    break
                thunk = oft or ft
                toff = rva2off(thunk)
                k = 0
                step = 8 if pe32plus else 4
                while True:
                    v = (
                        u64(b, toff + k * step)
                        if pe32plus
                        else u32(b, toff + k * step)
                    )
                    if v == 0:
                        break
                    if v & (1 << 63 if pe32plus else 1 << 31):
                        print(f"    ordinal {v & 0xFFFF}")
                    else:
                        ho = rva2off(v)
                        if ho is not None:
                            hint = u16(b, ho)
                            nm = b[ho + 2 : b.index(b"\0", ho + 2)].decode(
                                "ascii", "replace"
                            )
                            print(f"    {nm} (hint {hint})")
                    k += 1
                j += 1
        i += 1


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
