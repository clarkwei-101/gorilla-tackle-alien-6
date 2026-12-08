// 精确计算"未命中"路径读取的字节范围
// 0x58A8B11  mov eax, edx           ; eax = edx
// 0x58A8B13  and edx, 0Fh           ; edx = (count*16) & 0xF
// 0x58A8B16  mov r8d, esi
// 0x58A8B19  shr eax, 4h            ; eax = count*16 >> 4 = count
// 0x58A8B1C  imul rax, rax, 190h    ; rax = count * 0x190
// 0x58A8B23  add rcx, rax           ; rcx = 表 + count*0x190
// 0x58A8B26  lea rax, [rdx+rdx*2]   ; rax = slot*3
// 0x58A8B2A  mov rdi, [rcx+rax*8+20h]  ; 读 8 字节 @ rcx + slot*24 + 0x20
// 0x58A8B2F  mov ebx, [rcx+rax*8+18h]  ; 读 4 字节 @ rcx + slot*24 + 0x18
//
// 槽号 slot = (count*16) & 0xF.
// count*16 是 16 的倍数, 所以 (count*16)&0xF 恒为 0 !!
// => slot 恒为 0 => rax = 0
// => 读 [表 + count*0x190 + 0x20] (8 字节) 和 [表 + count*0x190 + 0x18] (4 字节)
//
// 所以读到的最高字节 = count*0x190 + 0x20 + 8 = count*0x190 + 0x28
// 需要的分配 >= count*0x190 + 0x28
// 分配 (count+1)*0x190 = count*0x190 + 0x190 >= count*0x190 + 0x28  ✓ (0x190 > 0x28)

const BUCKET = 0x190;
console.log('精确读范围分析:');
console.log('  slot = (count*16) & 0xF = 0  (count*16 恒为 16 的倍数)');
console.log('  读 [表 + count*0x190 + 0x18 .. +0x28]');
console.log('');
console.log('count   分配        读到的最高偏移   需要           结果');
for (const count of [0, 1, 2, 4, 8, 16, 32]) {
  const alloc = (count + 1) * BUCKET;
  const readEnd = count * BUCKET + 0x28;
  const need = count * BUCKET + 0x28;
  console.log(
    `${String(count).padStart(4)}   ${String(alloc).padStart(7)} (0x${alloc.toString(16)})   ${String(readEnd).padStart(12)} (0x${readEnd.toString(16)})   ${String(need).padStart(7)}   ${readEnd <= alloc ? 'OK' : '越界!'}`
  );
}
console.log('');
console.log('注意: 补丁前分配 = count*0x190, 读到 count*0x190+0x28 -> 越界 0x28 字节 (40 字节)');
console.log('      count=0 时分配 0 字节 -> 表指针为 NULL -> 读 NULL+0x20 -> 访问冲突');
console.log('补丁后分配 = (count+1)*0x190, 多出 0x190 = 400 字节, 需要 0x28 = 40 字节 -> 富余 360 字节');
