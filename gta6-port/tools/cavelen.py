"""Compute the navmesh cave length and disassemble it, to see what sits at the crash offset."""
import re
import subprocess
import sys

SRC = r"F:\GTA6\PLA\移植启动器整合版v0.2.2\GAMER520\02-mandy\d3d12\crates\leonida-loader\src\navmesh.rs"

text = open(SRC, encoding="utf-8").read()
body = text.split("pub(crate) fn bytes() -> Vec<u8> {", 1)[1].split("\n}", 1)[0]

# Collect the byte literals pushed into b.
pushed = []
for m in re.finditer(r"b\.extend_from_slice\(&\[([^\]]*)\]\)", body):
    vals = [int(x.strip(), 16) for x in m.group(1).split(",") if x.strip()]
    pushed.append(vals)

print(f"push count: {len(pushed)}")
total = sum(len(v) for v in pushed)
print(f"total bytes: {total}")

cave = bytes(b for v in pushed for b in v)

CAVE_RVA = 0x5F40966
print(f"cave rva: 0x{CAVE_RVA:x}, ends at 0x{CAVE_RVA + total:x}")
print(f"CAVE_LEN limit: 154")

# write it out
out = r"F:\GTA6\CACHE\Leonida\d3d12\cave_now.bin"
import os
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "wb").write(cave)
print(f"written to {out}")

# Disassemble with llvm-mc / objdump
try:
    r = subprocess.run(["F:\\GTA6\\TOOLS\\llvm-mc\\llvm-mc.exe", "-triple=x86_64-pc-windows-msvc",
                        "-disassemble", "-output-asm-variant=1", out],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        r = subprocess.run(["F:\\GTA6\\TOOLS\\llvm-mc\\llvm-mc.exe", "-triple=x86_64-pc-windows-msvc",
                            "-disassemble", out], capture_output=True, text=True, timeout=60)
    print(r.stdout[:4000])
    if r.stderr:
        print("STDERR:", r.stderr[:800])
except Exception as e:
    print("mc failed:", e)
