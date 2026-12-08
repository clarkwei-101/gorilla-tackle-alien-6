// 打印 RVA 附近的字节 (找 int3 断言点)
// 用法: node peek.js <exe> <rva> [before] [after]
const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);
const rva = parseInt(process.argv[3], 16);
const before = parseInt(process.argv[4] || '40', 16);
const after = parseInt(process.argv[5] || '40', 16);

const pe = b.readUInt32LE(0x3c);
const n = b.readUInt16LE(pe + 6);
const os = b.readUInt16LE(pe + 0x18);
const ss = pe + 0x18 + os;
let off = -1, sec = '';
for (let i = 0; i < n; i++) {
  const o = ss + i * 40;
  const va = b.readUInt32LE(o + 12), vs = b.readUInt32LE(o + 8);
  const rs = b.readUInt32LE(o + 16), ro = b.readUInt32LE(o + 20);
  const nm = b.toString('ascii', o, o + 8).replace(/\0+$/, '');
  if (rva >= va && rva < va + Math.max(vs, rs)) { off = ro + (rva - va); sec = nm; break; }
}
if (off < 0) { console.error('RVA 不在文件内'); process.exit(1); }
const start = Math.max(0, off - before);
const end = Math.min(b.length, off + after);
for (let i = start; i < end; i += 16) {
  const chunk = b.subarray(i, Math.min(i + 16, end));
  const hex = [...chunk].map(x => x.toString(16).padStart(2, '0')).join(' ');
  const asc = [...chunk].map(x => (x >= 32 && x < 127) ? String.fromCharCode(x) : '.').join('');
  const at = '0x' + (rva - before + (i - start)).toString(16).toUpperCase();
  console.log(`${at.padEnd(12)} ${hex.padEnd(47)} ${asc}`);
}
console.log(`\n段: ${sec}  目标 RVA=0x${rva.toString(16).toUpperCase()} 文件偏移=0x${off.toString(16).toUpperCase()}`);
