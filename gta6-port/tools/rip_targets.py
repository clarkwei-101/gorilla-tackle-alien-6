#!/usr/bin/env python
"""rip_targets.py <image.dll> <start> <len>
列出片段中所有 rip 相对内存操作的目标地址。"""
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86 import X86_OP_MEM, X86_REG_RIP


def main():
    path, start, length = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0)
    with open(path, "rb") as f:
        data = f.read()
    chunk = data[start:start + length]
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    for ins in md.disasm(chunk, start):
        for op in ins.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                target = ins.address + ins.size + op.mem.disp
                print(f"0x{ins.address:08X}  {ins.mnemonic:8} {ins.op_str:38}  -> 0x{target:08X}")


if __name__ == "__main__":
    main()
