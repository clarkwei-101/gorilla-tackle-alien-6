#!/usr/bin/env python
"""disasm.py <image.dll> <start_rva> <length> [--base 0x...]
反汇编 leonida 映像中的代码片段。

注意: 映像的 .text 节 VirtAddr=0x1000 而 PointerToRawData=0x400,
所以 RVA 与文件偏移相差 0xC00。命令行给的是 RVA, 这里先换算成文件偏移。
"""
import sys
import struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

SECTIONS = []


def load_sections(path):
    global SECTIONS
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
    SECTIONS = secs
    return d


def rva_to_off(rva):
    for name, va, vsz, rp, rsz in SECTIONS:
        if va <= rva < va + max(vsz, rsz):
            return rva - va + rp
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = [a for a in sys.argv[1:] if a.startswith("--")]
    path = args[0]
    start = int(args[1], 0)
    length = int(args[2], 0)
    base = 0x140000000
    for o in opts:
        if o.startswith("--base="):
            base = int(o.split("=", 1)[1], 0)

    data = load_sections(path)
    off = rva_to_off(start)
    if off is None:
        print(f"RVA 0x{start:X} is not in any section")
        return
    chunk = data[off:off + length]
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = False
    for ins in md.disasm(chunk, base + start):
        raw = " ".join(f"{b:02x}" for b in ins.bytes)
        print(f"0x{ins.address - base:08X}  {raw:<28} {ins.mnemonic} {ins.op_str}")

if __name__ == "__main__":
    main()
