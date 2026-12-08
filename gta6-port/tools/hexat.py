"""Hex dump of the title's code at an RVA, with a one-line disassembly.

Usage: python hexat.py <rva> [len]
"""
import sys
import struct
import capstone

EXE = r"F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"

rva = int(sys.argv[1], 0)
length = int(sys.argv[2]) if len(sys.argv) > 2 else 32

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


def off_of(rva):
    for name, va, vs, ra, rs in secs:
        if va <= rva < va + max(vs, rs):
            return ra + (rva - va)
    return None


with open(EXE, "rb") as f:
    f.seek(off_of(rva))
    blob = f.read(length)

print("bytes:", " ".join(f"{b:02x}" for b in blob))
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
for ins in md.disasm(blob, rva):
    print(f"{ins.address:#x}  {ins.bytes.hex(' '):<28} {ins.mnemonic}\t{ins.op_str}")
