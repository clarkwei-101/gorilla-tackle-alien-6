"""Dump the navmesh cave bytes out of the game's .text to see what got written."""
import sys

CAVE_RVA = 0x5F40966
CAVE_LEN = 154
DELTA = 0xC00  # .text VirtAddr 0x1000 - RawPtr 0x400


def rva_to_off(rva: int) -> int:
    return rva - 0x1000 + 0x400


path = sys.argv[1]
data = open(path, "rb").read()
off = rva_to_off(CAVE_RVA)
cave = data[off:off + CAVE_LEN]

print(f"cave rva 0x{CAVE_RVA:x} file off 0x{off:x}")
print(f"len {len(cave)}")
print()
for i in range(0, len(cave), 16):
    chunk = cave[i:i + 16]
    hexs = " ".join(f"{b:02x}" for b in chunk)
    print(f"{CAVE_RVA + i:08x}  {hexs}")

# Where does the int3 padding start?
first_cc = None
for i, b in enumerate(cave):
    if b == 0xCC:
        first_cc = i
        break
if first_cc is not None:
    # find last non-cc byte before it
    end = first_cc
    for j in range(first_cc, -1, -1):
        if cave[j] != 0xCC:
            end = j + 1
            break
    print()
    print(f"int3 padding starts at cave offset 0x{first_cc:x} (rva 0x{CAVE_RVA + first_cc:x})")
    print(f"real bytes end at cave offset 0x{end:x} (rva 0x{CAVE_RVA + end:x}), length {end}")
