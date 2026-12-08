// 读取 title image 指定 RVA 的原始字节 (十六进制)
const fs = require('fs');
function parsePe(file) {
  const b = fs.readFileSync(file);
  const pe = b.readUInt32LE(0x3c);
  const n = b.readUInt16LE(pe + 6);
  const os = b.readUInt16LE(pe + 0x14);
  const ss = pe + 0x18 + os;
  const sections = [];
  for (let i = 0; i < n; i++) {
    const o = ss + i * 40;
    sections.push({ vs: b.readUInt32LE(o + 8), va: b.readUInt32LE(o + 12), rs: b.readUInt32LE(o + 16), ro: b.readUInt32LE(o + 20) });
  }
  return { b, sections };
}
function rvaToOff(pe, rva) {
  for (const s of pe.sections) {
    const span = Math.max(s.vs, s.rs);
    if (rva >= s.va && rva < s.va + span) return s.ro + (rva - s.va);
  }
  return -1;
}
const [file, rvaHex, lenHex] = process.argv.slice(2);
const pe = parsePe(file);
const rva = parseInt(rvaHex, 16);
const len = parseInt(lenHex || '16', 16);
const off = rvaToOff(pe, rva);
if (off < 0) { console.error('RVA 不在文件内'); process.exit(1); }
const bytes = pe.b.subarray(off, off + len);
console.log(`RVA 0x${rva.toString(16).toUpperCase()}  len=${len}`);
console.log([...bytes].map(x => x.toString(16).padStart(2, '0').toUpperCase()).join(' '));
console.log('pattern: ' + [...bytes].map(x => x.toString(16).padStart(2, '0').toUpperCase()).join(' '));
