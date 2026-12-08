"""Find call sites referencing a target RVA in .text — fast, byte-pattern based.

Usage: python find_calls.py <target_rva> [max_results]

How it works: a direct `call rel32` is the byte `E8` followed by a signed
32-bit displacement, so the target is known from the bytes alone:
`target = next_instruction_address + displacement`. Every `E8` byte in
`.text` is checked; the ones whose computed target matches are then
disassembled (one instruction only) so the output can name the call's
mnemonic and operands.

This is far faster than disassembling the whole section, which for a
100+ MB image takes minutes.
"""
import sys
import struct
import capstone

EXE = r"F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"


def sections(path):
    """The PE's sections: (name, virtual_address, virtual_size, raw_ptr, raw_size)."""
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
    target = int(sys.argv[1], 0)
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 40

    secs = sections(EXE)
    text = [s for s in secs if s[0] == ".text"][0]
    _name, text_va, _vs, text_ra, text_rs = text
    with open(EXE, "rb") as f:
        f.seek(text_ra)
        blob = f.read(text_rs)

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True

    count = 0
    at = 0
    n = len(blob)
    while at < n - 5:
        # Find the next `E8` (a direct call) without a full disassembly.
        i = blob.find(b"\xE8", at)
        if i < 0 or i + 5 > n:
            break
        at = i + 1
        disp = struct.unpack_from("<i", blob, i + 1)[0]
        rva = text_va + i
        # The displacement is measured from the end of the instruction.
        if rva + 5 + disp == target:
            # Only now is it worth decoding the one instruction.
            for ins in md.disasm(blob[i:i + 16], rva):
                if ins.address != rva:
                    break
                print(f"{rva:#x}\t{ins.mnemonic} {ins.op_str}")
                break
            count += 1
            if count >= limit:
                break

    print(f"-- {count} call sites --")
    return 0


if __name__ == "__main__":
    sys.exit(main())
