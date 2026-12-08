// 把可执行文件里的一段代码抽成独立 PE/原始二进制, 供 dumpbin 反汇编
// 用法: node extract-code.js <exe> <startRva> <length> <out.bin>
const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);
const startRva = parseInt(process.argv[3], 16);
const len = parseInt(process.argv[4], 16);
const out = process.argv[5];

const pe = b.readUInt32LE(0x3c);
const n = b.readUInt16LE(pe + 6);
const os = b.readUInt16LE(pe + 0x14);
const ss = pe + 0x18 + os;
let off = -1;
for (let i = 0; i < n; i++) {
  const o = ss + i * 40;
  const va = b.readUInt32LE(o + 12), vs = b.readUInt32LE(o + 8);
  const rs = b.readUInt32LE(o + 16), ro = b.readUInt32LE(o + 20);
  if (startRva >= va && startRva < va + Math.max(vs, rs)) { off = ro + (startRva - va); break; }
}
if (off < 0) { console.error('RVA 不在文件内'); process.exit(1); }
fs.writeFileSync(out, b.subarray(off, off + len));
console.log(`已写出 ${out}: RVA 0x${startRva.toString(16).toUpperCase()} 起 ${len} 字节 (文件偏移 0x${off.toString(16).toUpperCase()})`);
