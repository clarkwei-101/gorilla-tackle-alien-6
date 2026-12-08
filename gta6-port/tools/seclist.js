// 精确的 RVA -> 文件偏移 映射 (含所有段), 列出段表
const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);
const pe = b.readUInt32LE(0x3c);
const n = b.readUInt16LE(pe + 6);
const os = b.readUInt16LE(pe + 0x14);
const ss = pe + 0x18 + os;
console.log(`ImageBase=0x${b.readBigUInt64LE(pe + 0x18 + os).toString(16)}`);
for (let i = 0; i < n; i++) {
  const o = ss + i * 40;
  const nm = b.toString('ascii', o, o + 8).replace(/\0+$/, '');
  const vs = b.readUInt32LE(o + 8), va = b.readUInt32LE(o + 12);
  const rs = b.readUInt32LE(o + 16), ro = b.readUInt32LE(o + 20);
  console.log(`${nm.padEnd(10)} VA=0x${va.toString(16).padStart(8,'0')} VS=0x${vs.toString(16).padStart(8,'0')} Raw=0x${ro.toString(16).padStart(8,'0')}+0x${rs.toString(16).padStart(8,'0')}`);
}
