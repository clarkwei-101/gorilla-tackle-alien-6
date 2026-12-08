"""The layout of the first level's bucket, worked out from the builder's code.

From the builder:
  cmp r14b, byte ptr [rbx + r15]        ; the tag, one byte each, sixteen of them
  lea rax, [r15 + r15*2]                ; rax = r15 * 3
  lea rdx, [rbx + rax*8 + 0x10]         ; the key, at +0x10 + r15*24
  mov byte ptr [r10 + rax], cl          ; the tag byte, at +0x00 + r15*3
  lea rcx, [r10 + rax*8 + 0x18]         ; the descriptor, at +0x18 + r15*24
"""
L1_BUCKET = 0x190
STRIDE = 24

print(f"L1 bucket size: {L1_BUCKET:#x} = {L1_BUCKET} bytes")
print(f"stride per tag: {STRIDE}")
print()
print("slot r (tag index r):")
for r in range(4):
    key = 0x10 + r * STRIDE
    desc = 0x18 + r * STRIDE
    print(f"  r={r}: the key at +{key:#04x}, the descriptor at +{desc:#04x}")
print()

# The descriptor is three fields: the number of buckets (dword), the number of
# slots (dword), and the table (qword). Sixteen bytes.
print("the descriptor's fields (relative to the descriptor):")
print("  +0x00: the number of buckets of the second level")
print("  +0x04: the number of slots of the second level")
print("  +0x08: the table of the second level")
print()

# How many tags does a bucket hold? The tags are 16 bytes, one per tag, so
# there are sixteen tags and sixteen slots.
print("sixteen tags, so sixteen slots")
last_key = 0x10 + 15 * STRIDE
last_desc = 0x18 + 15 * STRIDE
print(f"the last key is at +{last_key:#x}, the last descriptor at +{last_desc:#x}")
print(f"the last descriptor ends at +{last_desc + 16:#x}")
print(f"the bucket is {L1_BUCKET:#x} bytes, so it ends at +{L1_BUCKET - 1:#x}")
print()
print(f"so the slot area is exactly filled: {last_desc + 16} == {L1_BUCKET}? "
      f"{last_desc + 16 == L1_BUCKET}")
print()

print("what the fixup writes for slot 0:")
print(f"  the table at   +0x20  (the descriptor's +0x08, and the base +0x18 + 0x08)")
print(f"  the count at   +0x18  (the descriptor's +0x00)")
print("  the slot count at +0x1c (the descriptor's +0x04) -- NOT written")
