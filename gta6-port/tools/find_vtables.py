"""Find vtable-like tables in .rdata: a run of pointers into .text.

Usage: python find_vtables.py <slot_hex> [max_hits]

Prints tables whose slot at <slot_hex> is zero while the slot before it is a
code address in .text.
"""
import sys
import struct

EXE = r"F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"

slot = int(sys.argv[1], 0) // 8
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 40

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

TEXT_VA, TEXT_VS = secs[0][1], secs[0][2]
RDATA = [s for s in secs if s[0] == ".rdata"][0]
name, va, vs, ra, rs = RDATA
with open(EXE, "rb") as f:
    f.seek(ra)
    blob = f.read(rs)

IMAGE_BASE = 0x180000000  # the title's preferred base; check later


def is_code(p):
    # p is a file-relative pointer (as stored before relocation); .text is at
    # file offset 0x400 for rva 0x1000
    rva = p
    return 0x1000 <= rva < 0x1000 + TEXT_VS


hits = 0
n = len(blob) // 8
words = struct.unpack_from(f"<{n}Q", blob, 0)
for i in range(len(words) - slot):
    prev = words[i + slot - 1]
    cur = words[i + slot]
    if cur != 0:
        continue
    if not is_code(prev):
        continue
    # check a few slots before are code too
    ok = all(is_code(words[i + k]) for k in range(max(0, slot - 3), slot))
    if not ok:
        continue
    rva_table = va + i * 8
    print(
        f"table rva {rva_table:#x} slot+{slot*8:#x}=0  slot+{(slot-1)*8:#x}={prev:#x}",
        end="",
    )
    print(
        "   slots:",
        " ".join(f"{words[i+k]:#x}" for k in range(slot + 1, min(slot + 5, len(words) - i))),
    )
    hits += 1
    if hits >= limit:
        break
print(f"-- {hits} --")
