#!/usr/bin/env python
"""cavecheck.py <hexfile> <rva>  —— 用 capstone 反汇编一段字节，字节从文件读。

用法: python cavecheck.py cave.bin 0x5f40966
"""
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

data = open(sys.argv[1], "rb").read()
rva = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0
print(f"bytes: {len(data)}")
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = False
count = 0
for i in md.disasm(data, rva):
    print("%08x  %-32s %s %s" % (i.address, i.bytes.hex(" "), i.mnemonic, i.op_str))
    count += 1
if count == 0:
    print("(capstone did not decode anything)")
