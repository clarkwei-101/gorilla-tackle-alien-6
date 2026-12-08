"""Recompute the two jump displacements in the navmesh cave, exactly."""
CAVE_RVA = 0x5F40966

# The instruction sequence with the corrected displacements, in order.
# Each entry: (rva, mnemonic, length)
seq = [
    (0x5F40966, "sub rsp, 0x40", 4),
    (0x5F4096A, "mov r12, rsi", 3),
    (0x5F4096D, "mov rax, [rip+d]", 7),
    (0x5F40974, "imul rax, rax, 0x190", 7),
    (0x5F4097B, "add rax, [rip+d]", 7),
    (0x5F40982, "mov r13, rax", 3),
    (0x5F40985, "vpbroadcastb xmm0, [rip+d]", 9),
    (0x5F4098E, "vmovdqu [r13], xmm0", 6),
    (0x5F40994, "vpxor xmm1, xmm1, xmm1", 4),
    (0x5F40998, "vmovdqu [rsp+20h], xmm1", 6),
    (0x5F4099E, "lea rcx, [rsp+20h]", 5),
    (0x5F409A3, "mov edx, 2", 5),
    (0x5F409A8, "call 0x5b91aa0", 5),
    (0x5F409AD, "mov r14, [rsp+28h]", 5),
    (0x5F409B2, "vmovdqu [r14], xmm0", 4),
    (0x5F409B7, "vmovdqu [r14+910h], xmm0", 9),
    (0x5F409C0, "xor eax, eax", 2),
    (0x5F409C2, "mov dword [r14+18h], eax", 4),
    (0x5F409C6, "mov qword [r14+20h], rax", 4),
    (0x5F409CA, "mov [r13+20h], r14", 4),
    (0x5F409CE, "mov dword [r13+18h], 2", 8),
    (0x5F409D6, "mov rax, [r12+8h]", 5),
    (0x5F409DB, "test rax, rax", 3),
    (0x5F409DE, "jne have_list", 2),
    (0x5F409E0, "mov [r12+8h], r13", 5),
    (0x5F409E5, "and dword [r12+4h], 0", 7),
    (0x5F409EC, "jmp done", 2),
    (0x5F409EE, "have_list: cmp dword [r12+4h], 0", 6),
    (0x5F409F4, "done: add rsp, 0x40", 4),
    (0x5F409F8, "ret", 1),
]

# check the layout is contiguous
ok = True
for i in range(len(seq) - 1):
    end = seq[i][0] + seq[i][2]
    if end != seq[i + 1][0]:
        print(f"  !! gap/overlap at {seq[i][1]}: ends 0x{end:x}, next 0x{seq[i+1][0]:x}")
        ok = False
print("layout contiguous:", ok)
print()

by_mnem = {m: r for r, m, n in seq}
jne_at = by_mnem["jne have_list"]
jmp_at = by_mnem["jmp done"]
have_list_at = by_mnem["have_list: cmp dword [r12+4h], 0"]
done_at = by_mnem["done: add rsp, 0x40"]

print(f"jne at 0x{jne_at:x} (2 bytes) -> next_ip 0x{jne_at+2:x}")
print(f"jmp at 0x{jmp_at:x} (2 bytes) -> next_ip 0x{jmp_at+2:x}")
print(f"have_list (cmp) at 0x{have_list_at:x}")
print(f"done (add rsp) at 0x{done_at:x}")
print()

d_jne = have_list_at - (jne_at + 2)
d_jmp = done_at - (jmp_at + 2)
print(f"=> jne disp = 0x{d_jne:x}  ({d_jne})")
print(f"=> jmp disp = 0x{d_jmp:x}  ({d_jmp})")
print()

# sanity: the crash was at 0x5f409f5
print(f"previous bad jne target: 0x{jne_at+2+0x12:x}")
print(f"previous bad jmp target: 0x{jmp_at+2+0x05:x}")
print(f"cave end with new layout: 0x{done_at+4+1:x}  (cave len {done_at+5-CAVE_RVA})")
