"""列出 nvapi64.dll 的命名导出 (找 NvAPI_DRS_* 那几个)。

用法: py -3 nvapi-exports.py [dll路径]
"""
import struct
import sys

path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Windows\System32\nvapi64.dll"
d = open(path, "rb").read()
pe = struct.unpack_from("<I", d, 0x3C)[0]
nsec = struct.unpack_from("<H", d, pe + 6)[0]
optsz = struct.unpack_from("<H", d, pe + 20)[0]
opt = pe + 24
magic = struct.unpack_from("<H", d, opt)[0]
dd = opt + (112 if magic == 0x20B else 96)
exp_rva, exp_sz = struct.unpack_from("<II", d, dd)

secs = []
for i in range(nsec):
    o = opt + optsz + i * 40
    vs, va, rs, pr = struct.unpack_from("<IIII", d, o + 8)
    secs.append((va, vs, pr, rs))


def r2o(rva):
    for va, vs, pr, rs in secs:
        if va <= rva < va + max(vs, rs):
            return pr + (rva - va)
    return None


eo = r2o(exp_rva)
nfun = struct.unpack_from("<I", d, eo + 20)[0]
nname = struct.unpack_from("<I", d, eo + 24)[0]
aname = struct.unpack_from("<I", d, eo + 32)[0]
ao = r2o(aname)

names = []
for i in range(nname):
    off = struct.unpack_from("<I", d, ao + i * 4)[0]
    no = r2o(off)
    e = d.index(b"\0", no)
    names.append(d[no:e].decode("latin1"))

print(f"导出总数: {nname} (函数 {nfun})")
hits = [(i, n) for i, n in enumerate(names)
        if "DRS" in n or "Setting" in n or "Global" in n]
if not hits:
    print("没有命名导出 (只有序号导出)")
else:
    for i, n in hits:
        print(i, n)
