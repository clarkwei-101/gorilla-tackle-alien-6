// 在 RVA 附近寻找 0xCC (int3) 与其指令上下文
// 用法: node findint3.js <exe> <centerRva> [radius]
const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);
const center = parseInt(process.argv[3], 16);
const radius = parseInt(process.argv[4] || '2000', 16);

const pe = b.readUInt32LE(0x3c);
const n = b.readUInt16LE(pe + 6);
const os = b.readUInt16LE(pe + 0x18);
const ss = pe + 0x18 + os;
let off = -1;
for (let i = 0; i < n; i++) {
  const o = ss + i * 40;
  const va = b.readUInt32LE(o + 12), vs = b.readUInt32LE(o + 8);
  const rs = b.readUInt32LE(o + 16), ro = b.readUInt32LE(o + 20);
  if (center >= va && center < va + Math.max(vs, rs)) { off = ro + (center - va); break; }
}
if (off < 0) { console.error('RVA 不在文件内'); process.exit(1); }
const lo = Math.max(0, off - radius), hi = Math.min(b.length, off + radius);
const hits = [];
for (let i = lo; i < hi; i++) if (b[i] === 0xCC) hits.push(i);
console.log(`半径 ${radius} 内 int3 (0xCC) 数量: ${hits.length}`);
for (const h of hits) {
  const rva = center - (off - h);
  console.log(`  RVA 0x${rva.toString(16).toUpperCase()} (off 0x${h.toString(16).toUpperCase()})`);
}
// 打印 RVA=center 前后 8 字节，找 0xCC 是否就在那
for (let d = -8; d <= 8; d++) {
  const i = off + d;
  console.log(`  d=${d >= 0 ? '+' : ''}${d} -> 0x${b[i].toString(16).padStart(2,'0')} (RVA 0x${(center + d).toString(16).toUpperCase()})`);
}
