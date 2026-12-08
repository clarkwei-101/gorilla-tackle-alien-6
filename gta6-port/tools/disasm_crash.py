"""Disassemble around a fault site in the title image.

Usage: python disasm_crash.py <rva> <count>
"""
import sys
import struct
import capstone

EXE = r"F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"

rva = int(sys.argv[1], 0)
count = int(sys.argv[2]) if len(sys.argv) > 2 else 60


def read_at(off, n):
    with open(EXE, "rb") as f:
        f.seek(off)
        return f.read(n)


def rva_to_off(rva):
    with open(EXEX := EXE, "rb") as f:
        f.seek(0x3C)
        pe = struct.unpack("<I", f.read(4))[0]
        f.seek(pe + 0x18)
        magic = struct.unpack("<H", f.read(2))[0]
        f.seek(pe + 0x20)
        base = struct.unpack("<I", f.read(4))[0]
        f.seek(pe + 0x18 + (0x70 if magic == 0x20B else 0x60))
        # parse sections to map rva->offset
    with open(EXE, "rb") as f:
        f.seek(pe + 0x6)
        nsections = struct.unpack("<H", f.read(2))[0]
        f.seek(pe + 0x14)
        optsize = struct.unpack("<H", f.read(2))[0]
        sec = pe + 0x18 + optsize
        for _ in range(nsections):
            f.seek(sec)
            name = f.read(8).rstrip(b"\x00").decode("latin1")
            vsize, vaddr, rsize, raddr = struct.unpack("<IIII", f.read(16))
            f.read(12)
            chars = struct.unpack("<I", f.read(4))[0]
            if vaddr <= rva < vaddr + max(vsize, rsize):
                return raddr + (rva - vaddr), name
            sec += 40
    return None, None


off, sec = rva_to_off(rva)
if off is None:
    print("rva not mapped", rva)
    sys.exit(1)

blob = read_at(off, 0x400)
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
for ins in md.disasm(blob, rva):
    print(f"{ins.address:#x}\t{ins.mnemonic}\t{ins.op_str}")
    if ins.address >= rva + count * 6:
        break
