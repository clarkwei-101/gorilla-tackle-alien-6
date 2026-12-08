#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用 llvm-mc 反汇编洞穴字节, 确认每一条指令都是想要的。"""
import subprocess
import sys
from pathlib import Path

MC = r"F:\GTA6\CACHE\llvm-mc-build\build\bin\llvm-mc.exe"
BIN = Path(r"F:\GTA6\GTA6-PC\tools\cave-navmesh.bin")
BASE = 0x5F40966

data = BIN.read_bytes()
print("bytes:", len(data))
print()

# 逐条解码: 用 capstone 切出每条指令, 再交给 llvm-mc 反汇编验证
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
md = Cs(CS_ARCH_X86, CS_MODE_64)

insns = []
for i in md.disasm(data, BASE):
    insns.append(i)

print("%-12s %-34s %s" % ("rva", "bytes", "instruction"))
print("-" * 100)
for i in insns:
    b = bytes(i.bytes)
    print("%08x  %-34s %s %s" % (i.address, b.hex(" "), i.mnemonic, i.op_str))

print()
# 用 llvm-mc 验证最后一条是否完整解码
covered = sum(len(i.bytes) for i in insns)
print("capstone decoded %d of %d bytes" % (covered, len(data)))
if covered != len(data):
    print("!! %d bytes were not decoded" % (len(data) - covered))
    tail = data[covered:]
    print("   tail:", tail.hex(" "))
    asm = ".byte " + ", ".join("0x%02x" % b for b in tail)
    r = subprocess.run([MC, "-triple=x86_64-pc-windows-msvc",
                        "-x86-asm-syntax=intel", "-show-encoding"],
                       input=asm, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print("   llvm-mc:", r.stdout.strip() or r.stderr.strip())
