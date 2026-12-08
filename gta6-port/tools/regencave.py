"""Regenerate cave-navmesh.bin from the loader's own bytes, by running the Rust test."""
import re
import subprocess
from pathlib import Path

D3D12 = r"F:\GTA6\PLA\移植启动器整合版v0.2.2\GAMER520\02-mandy\d3d12"
OUT = Path(r"F:\GTA6\GTA6-PC\tools\cave-navmesh.bin")

r = subprocess.run(
    ["cargo", "test", "--package", "leonida-loader", "the_fixup_fits_in_the_hole", "--", "--nocapture"],
    cwd=D3D12, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
)
lines = r.stdout.splitlines()
hexes = []
for ln in lines:
    m = re.match(r"^[0-9a-f]{8}\s+((?:[0-9a-f]{2}\s+)+)$", ln.strip() + " ")
    if m:
        hexes.extend(m.group(1).split())

data = bytes(int(h, 16) for h in hexes)
OUT.write_bytes(data)
print(f"wrote {len(data)} bytes to {OUT}")

from capstone import Cs, CS_ARCH_X86, CS_MODE_64
md = Cs(CS_ARCH_X86, CS_MODE_64)
insns = list(md.disasm(data, 0x5F40966))
print()
for i in insns:
    print("%08x  %-34s %s %s" % (i.address, bytes(i.bytes).hex(" "), i.mnemonic, i.op_str))
print()
covered = sum(len(i.bytes) for i in insns)
print(f"capstone decoded {covered} of {len(data)} bytes")
if covered != len(data):
    print("!! tail not decoded:", data[covered:].hex(" "))
