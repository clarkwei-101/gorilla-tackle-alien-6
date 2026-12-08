"""Find every RIP-relative reference to a global in the image's .text.

Scans the whole section for the disp32 that would make an instruction's
target the wanted RVA, and prints the bytes around it.
"""
import struct
import sys

sys.path.insert(0, r"F:\GTA6\GTA6-PC\tools")
from ripdec import load  # noqa: E402

path = sys.argv[1]
target_rva = int(sys.argv[2], 16)

pe, secs = load(path)

for name, va, vsz, rp, rsz in secs:
    if name != ".text":
        continue
    blob = pe[rp:rp + rsz]
    hits = []
    for i in range(len(blob) - 4):
        disp = struct.unpack_from("<i", blob, i)[0]
        # The instruction ends at i+4; RIP at that point is va + i + 4.
        if va + i + 4 + disp == target_rva:
            hits.append(i)
    for i in hits:
        start = max(0, i - 7)
        print(f"rva 0x{va + start:x}: {blob[start:i + 8].hex(' ')}")
