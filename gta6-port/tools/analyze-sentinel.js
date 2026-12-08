// 校验 navmesh 哈希表哨兵桶越界的假设
// 分配: rdx = count * 0x190
// 查找 not-found 路径: rcx = table + count * 0x190, 再读 [rcx + slot*24 + 0x20]
// => 需要 count+1 个桶

const ENTRY = 0x190;     // 每桶 0x190 字节 (0x10 槽 * 0x18 + 0x10 头)
const SLOTS = 0x10;

for (const count of [0, 1, 2, 16]) {
  const alloc = count * ENTRY;
  const readEnd = (count + 1) * ENTRY;      // 读到哨兵桶末尾
  console.log(`count=${count}: 分配 ${alloc} 字节 (0x${alloc.toString(16)}), 读取到 0x${readEnd.toString(16)} => 越界 ${readEnd - alloc} 字节`);
}

console.log('\n--- 结论 ---');
console.log('count=0: 分配 0 字节, [983C0D0h]=NULL(early return), 查找时 rcx=NULL+0=NULL, 读 [NULL+0x20] => 访问冲突');
console.log('count>0: 分配 count*0x190, 但查找会读第 count+1 个桶 (哨兵) => 读越界');

console.log('\n--- 需要的最小分配 ---');
console.log('要保证 count 个桶 + 1 个哨兵桶全部可读:');
console.log('  分配大小 = (count+1) * 0x190');
console.log(`  count=1  => 2 * 0x190 = 0x${(2 * ENTRY).toString(16)} 字节`);
console.log(`  count=16 => 17 * 0x190 = 0x${(17 * ENTRY).toString(16)} 字节`);

console.log('\n--- 槽内偏移 ---');
console.log(`not-found 路径: slot = (count*16) & 0xF, 读 [rcx + slot*3*8 + 0x20]`);
console.log(`  槽内最大偏移 = 15*24 + 0x20 + 8 = ${15 * 24 + 0x20 + 8} = 0x${(15 * 24 + 0x20 + 8).toString(16)}`);
console.log(`  桶大小 0x190 = ${ENTRY}, 槽数组 0x10*0x18 = 0x${(SLOTS * 0x18).toString(16)}`);
console.log(`  0x${(SLOTS * 0x18).toString(16)} + 0x10 = 0x${(SLOTS * 0x18 + 0x10).toString(16)} = 桶大小 ✓`);
