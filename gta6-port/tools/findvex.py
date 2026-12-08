#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""在标题 dll 里找 vpbroadcastb / vmovdqu 的真实编码。"""
import struct
import sys
from collections import Counter

sys.path.insert(0, r"F:\GTA6\GTA6-PC\tools")
from ripdec import load

path = sys.argv[1]
d, secs = load(path)

# 找所有 C4 E2 79 78 05 (vpbroadcastb xmm0, [rip+d]) 与 C4 E3 7D 7F (vmovdqu xmm, xmm/m)
pats = {
    "vpbroadcastb xmm0,[rip] (C4 E2 79 78 05)": bytes.fromhex("c4e2797805"),
    "vpbroadcastb xmm0,[rip] (C4 E2 7D 78 05)": bytes.fromhex("c4e27d7805"),
    "vmovdqu xmm,[r/m] (C4 E3 7D 7F)": bytes.fromhex("c4e37d7f"),
    "vmovdqu xmm,[r/m] (C4 E2 7D 7F)": bytes.fromhex("c4e27d7f"),
}
for name, pat in pats.items():
    n = 0
    first = []
    start = 0
    while True:
        i = d.find(pat, start)
        if i < 0:
            break
        n += 1
        if len(first) < 6:
            first.append(d[i:i + 10].hex(" "))
        start = i + 1
    print("%-42s %6d  %s" % (name, n, first[:3]))

print()
# 统计 0F38 7F 与 0F 7F 的 C4 前缀使用
c = Counter()
start = 0
while True:
    i = d.find(b"\xc4", start)
    if i < 0:
        break
    if i + 4 < len(d):
        b2, b3, op, modrm = d[i + 1], d[i + 2], d[i + 3], d[i + 4]
        mmmmm = b2 & 0x1F
        if op == 0x7F:
            c["map=0F%02X pp=%d byte3=%02X modrm=%02X" % (mmmmm, b3 & 3, b3, modrm)] += 1
    start = i + 1
for k, v in c.most_common(20):
    print("%6d  %s" % (v, k))
