import sys

# --- 手工解码 VEX 3 字节前缀 ---
def decode_vex3(b2, b3, modrm):
    R = 1 - ((b2 >> 7) & 1)      # REX.R
    X = 1 - ((b2 >> 6) & 1)      # REX.X
    B = 1 - ((b2 >> 5) & 1)      # REX.B
    mmmmm = b2 & 0x1F
    W = (b3 >> 7) & 1
    vvvv = (~(b3 >> 3)) & 0xF
    L = (b3 >> 2) & 1
    pp = b3 & 0x3
    print(f"  byte2=0x{b2:02X}: REX.R={R} REX.X={X} REX.B={B} mmmmm={mmmmm:05b}")
    print(f"  byte3=0x{b3:02X}: W={W} vvvv={vvvv} L={L} pp={pp}")
    mod = (modrm >> 6) & 3
    reg = ((modrm >> 3) & 7) + (R << 3)
    rm = (modrm & 7) + (B << 3)
    print(f"  modrm=0x{modrm:02X}: mod={mod} reg={reg} rm={rm}")
    maps = {1: "0F", 2: "0F38", 3: "0F3A"}
    pfx = {0: "none", 1: "66", 2: "F3", 3: "F2"}
    print(f"  => map={maps.get(mmmmm, mmmmm)} prefix={pfx[pp]}")

print("=== 崩溃点字节 C4 40 C3 (后面是 CC CC 填充) ===")
decode_vex3(0x40, 0xC3, 0xCC)
