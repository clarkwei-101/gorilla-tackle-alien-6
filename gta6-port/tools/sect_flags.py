"""Print the section table with its flags decoded."""
import struct
import sys

sys.path.insert(0, r"F:\GTA6\GTA6-PC\tools")
from ripdec import load  # noqa: E402

path = sys.argv[1]
pe, secs = load(path)
peoff = struct.unpack_from("<I", pe, 0x3C)[0]
coff = peoff + 4
nsec = struct.unpack_from("<H", pe, coff + 2)[0]
optsz = struct.unpack_from("<H", pe, coff + 16)[0]
sec = coff + 20 + optsz

NAMES = [
    (0x00000020, "CODE"),
    (0x00000040, "IDATA"),
    (0x00000080, "UDATA"),
    (0x02000000, "DISCARD"),
    (0x04000000, "NOT_CACHED"),
    (0x08000000, "NOT_PAGED"),
    (0x10000000, "SHARED"),
    (0x20000000, "EXEC"),
    (0x40000000, "READ"),
    (0x80000000, "WRITE"),
]

for i in range(nsec):
    off = sec + i * 40
    name = pe[off : off + 8].rstrip(b"\0").decode()
    ch = struct.unpack_from("<I", pe, off + 36)[0]
    flags = " ".join(n for bit, n in NAMES if ch & bit)
    print(f"{name:10s} 0x{ch:08x}  {flags}")
