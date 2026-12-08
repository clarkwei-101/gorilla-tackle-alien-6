#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用 llvm-mc 计算一套洞穴指令的字节数。"""
import subprocess

MC = r"F:\GTA6\CACHE\llvm-mc-build\build\bin\llvm-mc.exe"

PLAN = """
sub rsp, 0x40
mov r12, rsi
mov rax, qword ptr [rip + 0]
imul rax, rax, 0x190
add rax, qword ptr [rip + 0]
mov r13, rax
vpbroadcastb xmm0, byte ptr [rip + 0]
vmovdqu xmmword ptr [r13], xmm0
vpxor xmm1, xmm1, xmm1
vmovdqu xmmword ptr [rsp + 0x20], xmm1
lea rcx, [rsp + 0x20]
mov edx, 2
call 0x5b91aa0
mov r14, qword ptr [rsp + 0x28]
vmovdqu xmmword ptr [r14], xmm0
vmovdqu xmmword ptr [r14 + 0x910], xmm0
xor eax, eax
mov dword ptr [r14 + 0x18], eax
mov qword ptr [r14 + 0x20], rax
mov qword ptr [r13 + 0x20], r14
mov dword ptr [r13 + 0x18], 2
mov rax, qword ptr [r12 + 8]
test rax, rax
jnz 0
mov qword ptr [r12 + 8], r13
and dword ptr [r12 + 4], 0
jmp 0
cmp dword ptr [r12 + 4], 0
add rsp, 0x40
ret
"""

r = subprocess.run([MC, "-triple=x86_64-pc-windows-msvc", "-x86-asm-syntax=intel",
                    "-show-encoding"],
                   input=PLAN, capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
total = 0
for line in r.stdout.splitlines():
    if "# encoding:" not in line:
        continue
    enc = line.split("# encoding:")[1]
    body = enc.strip().strip("[]").split(",")
    n = len(body)
    total += n
    print("%3d  %s" % (n, line.split("#")[0].strip()))
print("-" * 60)
print("total:", total, " (limit 154)")
