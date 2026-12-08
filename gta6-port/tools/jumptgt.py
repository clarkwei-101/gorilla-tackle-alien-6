"""Check the jump targets in the navmesh cave."""
CAVE_RVA = 0x5F40966

# From checkcave.py's disassembly:
# 05f409de  75 12        jne 0x5f409f2      <- 2-byte jne at 0x5f409de
# 05f409eb  eb 05        jmp 0x5f409f2      <- 2-byte jmp at 0x5f409eb
# 05f409ed  41 83 7c 24 04 00   cmp dword [r12+4h], 0   <- starts 0x5f409ed, 6 bytes
# 05f409f3  48 83 c4 40  add rsp, 0x40
# 05f409f7  c3           ret

jne_at = 0x5F409DE
jmp_at = 0x5F409EB
disp_jne = 0x12
disp_jmp = 0x05

t_jne = jne_at + 2 + disp_jne
t_jmp = jmp_at + 2 + disp_jmp

print(f"jne at 0x{jne_at:x} -> 0x{t_jne:x}")
print(f"jmp at 0x{jmp_at:x} -> 0x{t_jmp:x}")
print()
print(f"cmp dword [r12+4h],0  starts at 0x5f409ed (6 bytes) -> ends 0x5f409f3")
print(f"add rsp, 0x40          starts at 0x5f409f3 (4 bytes) -> ends 0x5f409f7")
print(f"ret                    at 0x5f409f7")
print()

# A jne rel8 with disp 0x12: target = next_ip + disp
# next_ip for jne = 0x5f409de + 2 = 0x5f409e0
# target = 0x5f409e0 + 0x12 = 0x5f409f2  <-- lands in the MIDDLE of the cmp!
for name, at, disp, size in [("jne", jne_at, disp_jne, 2), ("jmp", jmp_at, disp_jmp, 2)]:
    nxt = at + size
    tgt = nxt + disp
    print(f"{name}: next_ip=0x{nxt:x}, disp={disp} -> target 0x{tgt:x}", end="")
    if tgt == 0x5F409F2:
        print("   <== WRONG: lands inside the cmp instruction (0x5f409ed..0x5f409f3)")
    elif tgt == 0x5F409ED:
        print("   <== correct: the cmp")
    else:
        print("   <== ?")
