#!/usr/bin/env python
"""ripdec.py <image.dll> <rva> <len>  —— 列出区间内所有 RIP 相对内存操作的目标地址。

PE32+ 段映射：文件偏移 = RVA - VirtualAddress + PointerToRawData
"""
import sys
import struct


def load(path):
    with open(path, "rb") as f:
        d = f.read()
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    coff = pe + 4
    nsec = struct.unpack_from("<H", d, coff + 2)[0]
    optsz = struct.unpack_from("<H", d, coff + 16)[0]
    opt = coff + 20
    sec = opt + optsz
    secs = []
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
    rva = int(sys.argv[2], 16)
    length = int(sys.argv[3], 16)
    d, secs = load(path)
    off = rva_to_off(secs, rva)
    if off is None:
        print("RVA not mapped")
        return
    chunk = d[off:off + length]

    # RIP 相对寻址：opcode 后紧跟 4 字节 disp32
    # 覆盖常见 ModRM 编码
    hits = []
    i = 0
    while i < len(chunk) - 6:
        # 0x8B /r 且 mod==00 且 rm==101 (rip+disp32)
        # 0x89 /r 同理 (mov [rip+d], reg)
        # 0x39 /r (cmp)
        # 0x03, 0x39, 0x3B, 0x0F8x
        op = chunk[i]
        two = chunk[i + 1] if i + 1 < len(chunk) else 0
        # 带 REX.W 前缀的 0x8B
        if op in (0x48, 0x4C, 0x44, 0x49) and two in (0x8B, 0x89, 0x03, 0x39, 0x3B):
            modrm = chunk[i + 2]
            if (modrm & 0xC7) == 0x05:
                disp = struct.unpack_from("<i", chunk, i + 3)[0]
                tgt = rva + i + 7 + disp
                hits.append((rva + i, tgt, chunk[i:i + 7].hex(" ")))
                i += 7
                continue
        if op in (0x8B, 0x89, 0x03, 0x39, 0x3B, 0x8D) and (chunk[i + 1] & 0xC7) == 0x05:
            disp = struct.unpack_from("<i", chunk, i + 2)[0]
            tgt = rva + i + 6 + disp
            hits.append((rva + i, tgt, chunk[i:i + 6].hex(" ")))
            i += 6
            continue
        # 0xC7 /0 [rip+disp32], imm32
        if op == 0xC7 and (chunk[i + 1] & 0xC7) == 0x05:
            disp = struct.unpack_from("<i", chunk, i + 2)[0]
            tgt = rva + i + 10 + disp
            hits.append((rva + i, tgt, chunk[i:i + 10].hex(" ")))
            i += 10
            continue
        # REX.W C7 /0 [rip+disp32], imm32
        if op in (0x48, 0x4C) and two == 0xC7 and (chunk[i + 2] & 0xC7) == 0x05:
            disp = struct.int_from_bytes if False else struct.unpack_from("<i", chunk, i + 3)[0]
            tgt = rva + i + 11 + disp
            hits.append((rva + i, tgt, chunk[i:i + 11].hex(" ")))
            i += 11
            continue
        i += 1

    for at, tgt, raw in hits:
        print(f"{at:08X}  ->  0x{tgt:08X}   {raw}")


if __name__ == "__main__":
    main()
