"""Find the places in the title's code that write the L1 bucket count (0x983C0C8)."""
import sys

sys.path.insert(0, r"F:\GTA6\GTA6-PC\tools")
from ripdec import load, rva_to_off  # noqa: E402
from capstone import Cs, CS_ARCH_X86, CS_MODE_64  # noqa: E402

path = sys.argv[1]
L1_COUNT_RVA = 0x983C0C8

pe, secs = load(path)

# Look for the instruction that writes [rip+d] where the target is L1_COUNT_RVA.
# Scan .text for '48 01 05' / '48 03 05' / '41 01 05' ... with a 4-byte disp.
text = None
for name, va, vsz, rp, rsz in secs:
    if name == ".text":
        text = (va, vsz, rp, rsz)
        break
if not text:
    print("no .text")
    sys.exit(1)

va, vsz, rp, rsz = text
start = rp
length = rsz
blob = pe[start:start + length]

md = Cs(CS_ARCH_X86, CS_MODE_64)
hits = []
# Walk the code in the .text and look for stores/incs whose rip-relative target is the count.
for i in md.disasm(blob, va):
    op = i.op_str
    if "rip" not in op:
        continue
    # the displacement is the last immediate; compute the target
    disp = None
    for part in op.split(","):
        part = part.strip()
        if part.startswith("0x"):
            try:
                disp = int(part, 16)
            except ValueError:
                pass
    if disp is None:
        continue
    # try as signed
    if disp > 0x7FFFFFFF:
        disp -= 0x100000000
    target = i.address + i.size + disp
    if target == L1_COUNT_RVA:
        hits.append((i.address, bytes(i.bytes).hex(" "), i.mnemonic, i.op_str))

print(f"references to L1_COUNT_RVA (0x{L1_COUNT_RVA:x}) in .text:")
for a, b, m, o in hits:
    print(f"  {a:08x}  {b:<28} {m} {o}")
print(f"total: {len(hits)}")
