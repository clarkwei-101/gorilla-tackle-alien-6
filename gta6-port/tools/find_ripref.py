"""Find every rip-relative reference to a given RVA, by scanning for the
encoding of the displacement rather than by decoding every instruction.

`add reg, [rip+d]` / `mov reg, [rip+d]` / `inc dword [rip+d]` and friends all
carry the 4-byte displacement right after the opcode bytes, and the target is
`next_ip + disp`.
"""
import struct
import sys

sys.path.insert(0, r"F:\GTA6\GTA6-PC\tools")
from ripdec import load, rva_to_off  # noqa: E402

path = sys.argv[1]
TARGET = int(sys.argv[2], 16)

pe, secs = load(path)

# Every 4-byte little-endian value that, placed at some address `a`, makes
# `a + 4 + disp == TARGET` -- i.e. disp == TARGET - a - 4. So for each
# candidate position `a` in the file, the required disp is determined; we look
# for that byte pattern at every offset.

# Build the set of candidate displacements for a range of positions.
# .text in this image is ~120 MB, so we walk it in windows.

for name, va, vsz, rp, rsz in secs:
    if name != ".text":
        continue
    blob = pe[rp:rp + rsz]
    n = len(blob)
    hits = []
    # For each offset i (the position of the displacement field), the next ip
    # is (va + i + 4). We need disp = TARGET - (va + i + 4).
    for i in range(n - 4):
        nxt = va + i + 4
        d = TARGET - nxt
        if not (-0x80000000 <= d <= 0x7FFFFFFF):
            continue
        if blob[i:i + 4] != struct.pack("<i", d):
            continue
        # The opcode byte(s) before the displacement tell what it is.
        # Report the 8 bytes before for context.
        ctx_start = max(0, i - 8)
        ctx = blob[ctx_start:i + 4]
        hits.append((va + i - (i - ctx_start), ctx.hex(" ")))
    print(f"displacement fields found: {len(hits)}")
    for a, c in hits[:40]:
        print(f"  disp at 0x{a:x}: {c}")
    break
