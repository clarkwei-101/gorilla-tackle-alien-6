#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 navmesh.rs 生成的洞穴字节导出成二进制, 供 capstone 反汇编检查。"""
import subprocess
import sys
from pathlib import Path

RUNTIME = Path(r"F:\GTA6\PLA\移植启动器整合版v0.2.2\GAMER520\02-mandy\d3d12")
OUT = Path(r"F:\GTA6\GTA6-PC\tools\cave-navmesh.bin")

# 用一个临时的 rust 测试把 bytes() 写出来
TEST = r'''
#[test]
fn dump_the_cave() {
    let b = super::bytes();
    std::fs::write(r"F:\GTA6\GTA6-PC\tools\cave-navmesh.bin", &b).unwrap();
    println!("CAVE_LEN = {}", b.len());
}
'''

src = RUNTIME / "crates" / "leonida-loader" / "src" / "navmesh.rs"
text = src.read_text(encoding="utf-8")
if "dump_the_cave" not in text:
    marker = "#[cfg(test)]\nmod tests {"
    idx = text.index(marker)
    text = text[:idx] + TEST + "\n" + text[idx:]
    src.write_text(text, encoding="utf-8")
    print("added test")

r = subprocess.run(
    ["cargo", "test", "--profile", "diag", "-p", "leonida-loader",
     "navmesh::tests::dump_the_cave", "--", "--nocapture"],
    cwd=str(RUNTIME), capture_output=True, text=True, encoding="utf-8", errors="replace")
print(r.stdout[-2000:])
if r.returncode != 0:
    print(r.stderr[-3000:])
    sys.exit(1)
print("wrote", OUT, OUT.stat().st_size, "bytes")
