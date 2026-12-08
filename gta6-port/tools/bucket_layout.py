"""Work out the layout of the first level's bucket.

The builder walks the tags of a bucket (sixteen bytes at the front), then the
slots. Each slot is a key (dword) plus a second level descriptor of sixteen
bytes, and the stride of a slot is eight bytes.
"""
L1_BUCKET = 0x190
L2_BUCKET = 0x910

print(f"L1 bucket size: {L1_BUCKET:#x}")
print(f"L2 bucket size: {L2_BUCKET:#x}")
print()

# From the builder's code:
#   lea rdx, [rbx + rax*8 + 0x10]   ; the key, at +0x10 + rax*8
#   mov byte ptr [r10 + rax], cl     ; the tag, at +0x00 + rax
#   lea rcx, [r10 + rax*8 + 0x18]   ; the second level descriptor
#
# so for slot `rax`:
#   the key is at        +0x10 + rax*8
#   the descriptor is at +0x18 + rax*8
#
# The descriptor is three fields of the second level: the number of buckets, the
# number of slots, and the table.

print("slot layout (relative to the bucket's base):")
for rax in (0, 1, 2):
    print(f"  slot {rax}: key at +{0x10 + rax*8:#x}, descriptor at +{0x18 + rax*8:#x}")
print()

print("the descriptor's fields:")
for name, off in [("the number of buckets", 0x18), ("the number of slots", 0x1C), ("the table", 0x20)]:
    print(f"  +{off:#04x}: {name}")
print()

# How many slots does a bucket hold? The tags are sixteen bytes, and the slot
# area starts at +0x10. The bucket is 0x190 bytes.
# Each slot takes 8 bytes of stride, but the slot's own data is the key (4
# bytes) and the descriptor (16 bytes) = 20 bytes, laid out in 8-byte strides
# overlapping the next slot's key.
area = L1_BUCKET - 0x10
print(f"the slot area: {area:#x} bytes from +0x10")
print(f"the stride is 8, so {area // 8} slots")
print()
print("so the slot's key at +0x10 + rax*8 and the descriptor at +0x18 + rax*8")
print("overlap: the descriptor of slot rax is 16 bytes, and the key of slot")
print(f"rax+1 is at +{0x10 + (rax+1)*8:#x}, which is inside the descriptor of")
print(f"slot rax (+{0x18+rax*8:#x} .. +{0x18+rax*8+15:#x}).")
