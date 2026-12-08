#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用 capstone 反汇编候选编码, 确认它们真的是想要的指令。"""
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = False

# SIB: scale(2) index(3) base(3); index=100=none
SIB_NONE = 0x20  # 00 100 000
SIB_R13 = 0x25   # 00 100 101 -> r13 when REX.B=0
SIB_R14 = 0x26   # 00 100 110 -> r14 when REX.B=0
# base=100 (none) needs mod=00 -> r12/rsp etc

# byte2 variants: R̄ X̄ B̄ mmmmm
def b2(R, X, B):
    return (0 if R else 0x80) | (0 if X else 0x40) | (0 if B else 0x20) | 0x01

CASES = [
    # REX.B=0 -> B̄=1: byte2 = 1 1 1 00001 = 0xE1 ; SIB base=101 -> r13
    ("vmovdqu [r13], xmm0 (E1)", bytes([0xC4, 0xE1, 0x7A, 0x7F, 0x24, SIB_R13, 0x00])),
    # REX.B=0 -> B̄=1 ; SIB base=110 -> r14
    ("vmovdqu [r14], xmm0 (E1)", bytes([0xC4, 0xE1, 0x7A, 0x7F, 0x24, SIB_R14, 0x00])),
    ("vmovdqu [r14+910h] (E1)", bytes([0xC4, 0xE1, 0x7A, 0x7F, 0x84, SIB_R14, 0x10, 0x09, 0x00, 0x00])),
]

for name, data in CASES:
    out = []
    for i in md.disasm(data, 0x1000):
        out.append("%s %s" % (i.mnemonic, i.op_str))
    print("%-28s -> %s" % (name, "; ".join(out) if out else "(cannot decode)"))
