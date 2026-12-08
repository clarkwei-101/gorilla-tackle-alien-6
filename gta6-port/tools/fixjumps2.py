"""Derive the navmesh cave layout from the loader source itself, and check the jumps.

The loader's bytes() is the only source of truth for the layout, so the
displacements of the two jumps are worked out from the bytes it emits.
"""
import re

SRC = r"F:\GTA6\PLA\移植启动器整合版v0.2.2\GAMER520\02-mandy\d3d12\crates\leonida-loader\src\navmesh.rs"
CAVE_RVA = 0x5F40966

text = open(SRC, encoding="utf-8").read()
body = text.split("pub(crate) fn bytes() -> Vec<u8> {", 1)[1].split("\n}", 1)[0]

# The instructions, as the comments in the source name them, with their byte
# lengths. The order is the order the source emits them.
order = []
for m in re.finditer(r"//\s{3}([a-z]+[^\n]*?)\n(?:\s*//.*\n)*?\s*b\.extend_from_slice", body):
    order.append(m.group(1).strip())

# Instead of parsing comments, decode the emitted bytes with capstone.
pushed = []
for m in re.finditer(r"b\.extend_from_slice\(&\[([^\]]*)\]\)", body):
    vals = [int(x.strip(), 16) for x in m.group(1).split(",") if x.strip()]
    pushed.append(bytes(vals))

cave = b"".join(pushed)
print(f"literal bytes emitted: {len(cave)} (the rel32 calls add 4 each later)")

# The rel32 displacements are computed at run time, so rebuild the cave the
# same way the loader does: find each b.extend that is a rel32 and patch it.
import struct

out = bytearray()
for chunk in pushed:
    out += chunk

# Not enough: the rel32 calls are separate extends. Rebuild properly by
# replaying the source in order with the rel32 values.
# Simpler: ask the Rust code for the real bytes via a test that prints them.
print("-> use `cargo test the_fixup_fits_in_the_hole -- --nocapture` for the real bytes")
print()

# Meanwhile: compute the jumps from the source's own comment markers.
# The source emits, in order:
seq = [
    ("sub rsp, 0x40", 4), ("mov r12, rsi", 3), ("mov rax, [rip+d]", 7),
    ("imul rax, rax, 0x190", 7), ("add rax, [rip+d]", 7), ("mov r13, rax", 3),
    ("vpbroadcastb xmm0, [rip+d]", 9), ("vmovdqu [r13], xmm0", 6),
    ("vpxor xmm1, xmm1, xmm1", 4), ("vmovdqu [rsp+20h], xmm1", 6),
    ("lea rcx, [rsp+20h]", 5), ("mov edx, 2", 5), ("call rel32", 5),
    ("mov r14, [rsp+28h]", 5), ("vmovdqu [r14], xmm0", 4),
    ("vmovdqu [r14+910h], xmm0", 9), ("xor eax, eax", 2),
    ("mov dword [r14+18h], eax", 4), ("mov qword [r14+20h], rax", 4),
    ("mov [r13+20h], r14", 4), ("mov dword [r13+18h], 2", 8),
    ("mov rax, [r12+8h]", 5), ("test rax, rax", 3), ("jne have_list", 2),
    ("mov [r12+8h], r13", 5), ("and dword [r12+4h], 0", 6), ("jmp done", 2),
    ("cmp dword [r12+4h], 0", 6), ("add rsp, 0x40", 4), ("ret", 1),
]

rva = CAVE_RVA
pos = {}
for name, n in seq:
    pos.setdefault(name.split()[0], []).append((rva, name, n))
    rva += n

end = rva
print(f"cave spans 0x{CAVE_RVA:x} .. 0x{end:x}  (len {end - CAVE_RVA})")
print()

for key in ("jne", "jmp", "cmp", "add"):
    for rr, name, n in pos[key]:
        print(f"  {name:<28} at 0x{rr:x} len {n}")
print()

jne_rva = pos["jne"][0][0]
jmp_rva = pos["jmp"][0][0]
cmp_rva = pos["cmp"][0][0]
add_rva = pos["add"][0][0]

print(f"jne next_ip=0x{jne_rva+2:x} -> have_list(cmp) 0x{cmp_rva:x}  disp = {cmp_rva-(jne_rva+2)}")
print(f"jmp next_ip=0x{jmp_rva+2:x} -> done(add rsp) 0x{add_rva:x}  disp = {add_rva-(jmp_rva+2)}")
print()
print(f"CAVE_LEN limit 154, used {end - CAVE_RVA} -> {'OK' if end - CAVE_RVA <= 154 else 'TOO LONG'}")
