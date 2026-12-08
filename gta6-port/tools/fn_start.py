"""Find the function that contains an RVA, by walking back to the nearest
`int3` run that separates functions (the title's own padding) or a push.
"""
import sys

sys.path.insert(0, r"F:\GTA6\GTA6-PC\tools")
from ripdec import load, rva_to_off  # noqa: E402

path = sys.argv[1]
target = int(sys.argv[2], 16)
window = int(sys.argv[3]) if len(sys.argv) > 3 else 0x200

pe, secs = load(path)

# Walk back in 16-byte steps looking for a run of int3 (0xCC) of 4 or more.
off = rva_to_off(secs, target)
blob = pe[off - window:off]

run = 0
start = None
for i in range(len(blob) - 1, -1, -1):
    b = blob[i]
    if b == 0xCC:
        run += 1
        if run == 4 and start is None:
            start = i + run
    else:
        if run >= 4:
            start = i + run
            break
        run = 0

if start is None:
    print("no padding found")
    sys.exit(1)

fn = (target - window) + start
print(f"the function starts at 0x{fn:x} (target 0x{target:x}, offset {target - fn:#x})")
