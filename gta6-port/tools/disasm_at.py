"""Disassemble a range of the title's .text, by RVA.

Usage: python disasm_at.py <rva> [byte_count]

The RVA is the image's virtual address (what a crash report shows). The
section table is read from the PE itself, so the file offset is computed
correctly (RVA is not the file offset — see docs/tooling-notes.md).
"""
import sys
import struct
import capstone

EXE = r"F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"


def sections(path):
    with open(path, "rb") as f:
        f.seek(0x3C)
        pe = struct.unpack("<I", f.read(4))[0]
        f.seek(pe + 0x6)
        ns = struct.unpack("<H", f.read(2))[0]
        f.seek(pe + 0x14)
        opt = struct.unpack("<H", f.read(2))[0]
        sec = pe + 0x18 + opt
        out = []
        for _ in range(ns):
            f.seek(sec)
            name = f.read(8).rstrip(b"\x00").decode("latin1")
            vs, va, rs, ra = struct.unpack("<IIII", f.read(16))
            f.read(12)
            out.append((name, va, vs, ra, rs))
            sec += 40
    return out


def rva_to_off(rva, secs):
    for _name, va, vs, ra, rs in secs:
        if va <= rva < va + max(vs, rs):
            return ra + (rva - va)
    return None


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    rva = int(sys.argv[1], 0)
    count = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x60

    secs = sections(EXE)
    off = rva_to_off(rva, secs)
    if off is None:
        print(f"{rva:#x} is not in any section")
        return 1

    with open(EXE, "rb") as f:
        f.seek(off)
        blob = f.read(count)

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    for ins in md.disasm(blob, rva):
        raw = blob[ins.address - rva:ins.address - rva + ins.size].hex(" ")
        print(f"{ins.address:#010x}  {raw:<24}  {ins.mnemonic} {ins.op_str}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
