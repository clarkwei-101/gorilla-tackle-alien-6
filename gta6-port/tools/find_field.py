"""Find the instructions that read or write a struct field at a given offset.

Usage: python find_field.py <offset_hex> [mode]

  mode = read   (default)  : mov reg, [reg+off] / cmp / test ...
  mode = write            : mov [reg+off], reg

The scan is byte-based (no full disassembly): it looks for the REX.W forms of
`mov` with a ModRM whose displacement is the offset asked for. Both the
8-bit (disp8) and 32-bit (disp32) displacement encodings are covered — the
32-bit one matters, because MSVC picks disp32 whenever the offset does not
fit in a signed byte, which is the case for anything above +0x7f.

Both directions matter when tracking a field of a recycled struct: the read
tells where the value is used, the write tells where it is filled in. A field
that is read but never written is the bug.
"""
import sys
import struct

EXE = r"F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"

# ModRM: with mod=10 (a displacement follows), rm=100 means the displacement
# is disp32 and rm=101 means it is disp8. The other rm values take a disp8 too.
RM_SIB = 0b100
RM_DISP32 = 0b101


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


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    offset = int(sys.argv[1], 0)
    mode = sys.argv[2] if len(sys.argv) > 2 else "read"

    secs = sections(EXE)
    text = [s for s in secs if s[0] == ".text"][0]
    _n, text_va, _vs, text_ra, text_rs = text
    with open(EXE, "rb") as f:
        f.seek(text_ra)
        blob = f.read(text_rs)

    # `mov` is 0x88 (store) / 0x8a (load) with REX.W (0x48/0x4c).
    # Other opcodes that use the same ModRM shape (cmp 0x3b, test 0x85, ...)
    # are matched too when reading, since they also consume the field.
    if mode == "write":
        opcodes = (0x89,)
    else:
        opcodes = (0x8B, 0x3B, 0x39, 0x85)

    hits = []
    for i in range(len(blob) - 8):
        if blob[i] not in (0x48, 0x4C):
            continue
        if blob[i + 1] not in opcodes:
            continue
        modrm = blob[i + 2]
        mod = (modrm >> 6) & 3
        rm = modrm & 7
        if mod != 2:  # only the disp forms
            continue
        if rm == RM_SIB:
            sib = blob[i + 3]
            if (sib & 7) != RM_DISP32:
                continue  # base+index, no displacement
            disp = struct.unpack_from("<i", blob, i + 4)[0]
        elif rm == RM_DISP32:
            disp = struct.unpack_from("<b", blob, i + 3)[0]
        else:
            disp = struct.unpack_from("<i", blob, i + 3)[0]
        if disp == offset:
            hits.append(text_va + i)

    print(f"-- {len(hits)} {mode} sites for offset {offset:#x} --")
    for h in hits:
        print(f"{h:#x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
