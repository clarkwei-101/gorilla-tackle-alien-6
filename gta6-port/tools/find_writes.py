"""Search the .text of the title for instructions that write to a field at a
displacement, e.g. `mov qword ptr [reg + 0x80], reg`.

Usage: python find_writes.py <disp_hex> [max_hits]
"""
import sys
import struct
import capstone

EXE = r"F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"

disp = int(sys.argv[1], 0)
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 60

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

text = [s for s in secs if s[0] == ".text"][0]
with open(EXE, "rb") as f:
    f.seek(text[3])
    blob = f.read(text[4])

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True

hits = 0
CHUNK = 4 << 20
for base in range(0, len(blob), CHUNK):
    piece = blob[base : base + CHUNK]
    for ins in md.disasm(piece, text[1] + base):
        if not ins.operands:
            continue
        op = ins.operands[0]
        if op.type != capstone.x86.X86_OP_MEM:
            continue
        if op.mem.disp != disp:
            continue
        # a write: the first operand is the destination
        if ins.mnemonic.startswith(("mov", "lea")) and ins.operands[0].size:
            print(f"{ins.address:#x}\t{ins.mnemonic}\t{ins.op_str}")
            hits += 1
            if hits >= limit:
                break
    if hits >= limit:
        break
print(f"-- {hits} --")
