#!/usr/bin/env python
"""cave_check.py <image.dll>
从 leonida-loader 的 navmesh.rs 里取出代码洞的字节 (用 rust 单元测试不方便), 反汇编并检查。
这里直接从镜像里读: 洞在 RVA 0x5F40966, 写入后应为 154 字节。
用法: cave_check.py <image.dll> <rva> <len>
"""
import sys
import struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_64


def load(path):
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
    path, rva, length = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0)
    d, secs = load(path)
    off = rva_to_off(secs, rva)
    if off is None:
        print("RVA not in any section")
        return
    chunk = d[off:off + length]
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    for ins in md.disasm(chunk, rva):
        raw = " ".join(f"{x:02x}" for x in ins.bytes)
        print(f"0x{ins.address:08X}  {raw:<30} {ins.mnemonic} {ins.op_str}")


if __name__ == "__main__":
    main()
