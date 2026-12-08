#!/usr/bin/env python
"""verify_sites.py <image.dll>
逐个检查 vipatch.rs 中 NAV_MESH_SENTINEL 的 6 个 site:
- rva 处的实际字节是否等于 pattern
- pattern 在整个镜像中的唯一匹配位置 (用 bytes.find 加速)

注意: rva 是镜像的虚拟地址 (RVA), 而文件是按原始偏移存的。
.text 段的 VirtAddr 与 RawPtr 相差 0xC00, 所以必须先把 RVA 换算成文件偏移。
"""
import struct
import sys


def load_sections(path):
    """返回 [(name, virt_addr, virt_size, raw_ptr, raw_size), ...]"""
    with open(path, "rb") as f:
        d = f.read()
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    assert d[pe:pe + 4] == b"PE\0\0", "not a PE"
    coff = pe + 4
    nsec = struct.unpack_from("<H", d, coff + 2)[0]
    optsz = struct.unpack_from("<H", d, coff + 16)[0]
    opt = coff + 20
    sec = opt + optsz
    out = []
    for i in range(nsec):
        off = sec + i * 40
        name = d[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", d, off + 8)
        out.append((name, va, vsz, rp, rsz))
    return out


def rva_to_off(sections, rva):
    for name, va, vsz, rp, rsz in sections:
        if va <= rva < va + max(vsz, rsz):
            return rva - va + rp
    return None

SITES = [
    ("L1 builder: allocate-if-missing + count+1",
     "39 C7 76 49 48 89 F9 B2 57 E8 ?? ?? ?? ?? 89 C1 E8 ?? ?? ?? ??",
     0x1da580c),
    ("L1 allocator: skip check (jae->ja)",
     "39 0D ?? ?? ?? ?? 73 48 89 CE 48 8B 0D ?? ?? ?? ?? 48 85 C9 75 40",
     0x5b91a35),
    ("L1 allocator: size +1 bucket (190h)",
     "89 F0 B9 10 00 00 00 48 C7 05 ?? ?? ?? ?? 00 00 00 00 C7 05 ?? ?? ?? ?? 00 00 00 00 48 69 D0 90 01 00 00",
     0x5b91a4b),
    ("L2 builder: allocate-if-missing + count+1",
     "39 C3 76 45 48 89 D9 B2 57 E8 C9 E1 75 03 48 89 F1 89 C2",
     0x1da59a9),
    ("L2 allocator: skip check (jae->ja)",
     "39 11 73 3A 48 89 CF 48 8B 49 08 89 D6 48 85 C9 75 33 89 F0 B9 10 00 00 00 48 C7 47 08 00 00 00 00 C7 07 00 00 00 00 48 69 D0 10 09 00 00",
     0x5b91aa6),
    ("L2 allocator: size +1 bucket (910h)",
     "89 F0 B9 10 00 00 00 48 C7 47 08 00 00 00 00 C7 07 00 00 00 00 48 69 D0 10 09 00 00 E8 ?? ?? ?? ?? 48 89 47 08 48 85 C0 74 10",
     0x5b91ab8),
]


def to_bytes(pat):
    out = b""
    for tok in pat.split():
        out += b"\x00" if tok == "??" else bytes([int(tok, 16)])
    return out


def mask_of(pat):
    return [tok != "??" for tok in pat.split()]


def find_all(data, pat):
    """找到所有匹配 (固定字节) 的位置, 再校验通配位。"""
    pb = to_bytes(pat)
    mk = mask_of(pat)
    # 用最长的连续固定片段做锚点
    best = (0, 0)
    run = 0
    for i, m in enumerate(mk):
        if m:
            run += 1
            if run > best[1]:
                best = (i - run + 1, run)
        else:
            run = 0
    off, ln = best
    anchor = pb[off:off + ln]
    hits = []
    pos = 0
    while True:
        i = data.find(anchor, pos)
        if i < 0:
            break
        pos = i + 1
        s = i - off
        if s < 0 or s + len(pb) > len(data):
            continue
        if all((not mk[j]) or data[s + j] == pb[j] for j in range(len(pb))):
            hits.append(s)
    return hits


def main():
    path = sys.argv[1]
    with open(path, "rb") as f:
        data = f.read()
    sections = load_sections(path)
    print(f"image size = 0x{len(data):X}")
    all_ok = True
    for name, pat, rva in SITES:
        pb = to_bytes(pat)
        mk = mask_of(pat)
        off = rva_to_off(sections, rva)
        if off is None:
            print(f"--- {name}")
            print(f"    rva 0x{rva:X}: NOT MAPPED")
            all_ok = False
            continue
        expect = data[off:off + len(pb)]
        actual_ok = len(expect) == len(pb) and all(
            (not mk[j]) or expect[j] == pb[j] for j in range(len(pb)))
        hits = find_all(data, pat)
        print(f"--- {name}")
        print(f"    rva 0x{rva:X} (file 0x{off:X}): {'MATCH' if actual_ok else 'MISMATCH'}")
        if not actual_ok:
            all_ok = False
            print(f"      期望: {' '.join(t for t in pat.split())}")
            print(f"      实际: {' '.join(f'{b:02X}' for b in expect)}")
        print(f"    pattern 全镜像匹配数: {len(hits)}")
        for h in hits[:10]:
            delta = h - off
            print(f"      0x{h:X}" + (f"   (相对 rva {delta:+#x})" if delta else "   (== rva)"))
    print()
    print("全部 6 个 site 匹配" if all_ok else "有 site 不匹配")
    return 0 if all_ok else 1


if __name__ == "__main__":
    main()
