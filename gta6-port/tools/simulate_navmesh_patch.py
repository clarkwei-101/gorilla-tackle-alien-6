"""Apply the navmesh patches exactly as the loader does, and show the result.

The loader's `Site` has a `pattern`, an `at` (the offset into the pattern where the
change starts), a `new` (the bytes that go there) and an `rva` (where the pattern
is expected to be). The change is made at `rva + at`.
"""
import struct

import capstone

EXE = r"F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"

d = open(EXE, "rb").read()
pe = struct.unpack_from("<I", d, 0x3C)[0]
nsec = struct.unpack_from("<H", d, pe + 6)[0]
opt = struct.unpack_from("<H", d, pe + 20)[0]
secs = []
off = pe + 24 + opt
for i in range(nsec):
    b = d[off + i * 40: off + i * 40 + 40]
    vs, va, rs, raw = struct.unpack_from("<IIII", b, 8)
    secs.append((b[:8].rstrip(b"\0").decode("latin1"), va, vs, raw, rs))


def r2o(rva):
    for name, va, vs, raw, rs in secs:
        if va <= rva < va + max(vs, rs):
            return raw + (rva - va)
    raise KeyError(hex(rva))


# name, pattern-start rva, at, new
SITES = [
    ("L1 builder: jb + lea ecx,[rdi+1]", 0x1DA580C, 2, [0x72, 0x49, 0x8D, 0x4F, 0x01]),
    ("L2 builder: jb + lea ecx,[rbx+1]", 0x1DA59A9, 2, [0x72, 0x45, 0x8D, 0x4B, 0x01]),
    ("L1 allocator: ja", 0x5B91A35, 6, [0x77, 0x48]),
    ("L1 allocator: one bucket more", 0x5B91A4B, 0, [0x89, 0xF0, 0xFF, 0xC0, 0x6A, 0x10, 0x59]),
    ("L2 allocator: ja", 0x5B91AA6, 2, [0x77, 0x3A]),
    ("L2 allocator: one bucket more", 0x5B91AB8, 0, [0x89, 0xF0, 0xFF, 0xC0, 0x6A, 0x10, 0x59]),
]

PATTERNS = {
    0x1DA580C: "39 C7 76 49 48 89 F9 B2 57 E8 ?? ?? ?? ?? 89 C1 E8 ?? ?? ?? ??",
    0x1DA59A9: "39 C3 76 45 48 89 D9 B2 57 E8 C9 E1 75 03 48 89 F1 89 C2",
    0x5B91A35: "39 0D ?? ?? ?? ?? 73 48 89 CE 48 8B 0D ?? ?? ?? ?? 48 85 C9 75 40",
    0x5B91A4B: "89 F0 B9 10 00 00 00 48 C7 05 ?? ?? ?? ?? 00 00 00 00 C7 05 ?? ?? ?? ?? 00 00 00 00 48 69 D0 90 01 00 00",
    0x5B91AA6: "39 11 73 3A 48 89 CF 48 8B 49 08 89 D6 48 85 C9 75 33 89 F0 B9 10 00 00 00 48 C7 47 08 00 00 00 00 C7 07 00 00 00 00 48 69 D0 10 09 00 00",
    0x5B91AB8: "89 F0 B9 10 00 00 00 48 C7 47 08 00 00 00 00 C7 07 00 00 00 00 48 69 D0 10 09 00 00 E8 ?? ?? ?? ?? 48 89 47 08 48 85 C0 74 10",
}


def pat_bytes(text):
    return [None if t == "??" else int(t, 16) for t in text.split()]


img = bytearray(d)
bad = False
for name, rva, at, new in SITES:
    pat = pat_bytes(PATTERNS[rva])
    o = r2o(rva)
    for i, (p, f) in enumerate(zip(pat, img[o:o + len(pat)])):
        if p is not None and p != f:
            print(f"!! {name}: pattern byte {i} at {rva + i:#x} is {f:#04x}, not {p:#04x}")
            bad = True
    o2 = r2o(rva + at)
    print(f"{name}: at {rva + at:#x}: {img[o2:o2 + len(new)].hex(' ')} -> {bytes(new).hex(' ')}")
    img[o2:o2 + len(new)] = bytes(new)

if bad:
    print("\nA pattern does not match; the result below is not what the loader would produce.")

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

for base, length, label in [
    (0x5B91A30, 0x70, "L1 allocator"),
    (0x5B91AA0, 0x60, "L2 allocator"),
]:
    print(f"\n=== {label} at {base:#x} (patched) ===")
    o = r2o(base)
    for i in md.disasm(bytes(img[o:o + length]), base):
        print("  %#x: %-10s %s" % (i.address, i.mnemonic, i.op_str))
        if i.address > base + length - 8:
            break
