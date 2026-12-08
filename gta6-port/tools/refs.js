// 查找二进制中对某个 RIP 相对地址/绝对地址的引用
// 用法: node refs.js <exe> <hexaddr> [section]
//   找出所有 mov reg,[rip+disp] / mov [rip+disp],reg 等指向目标 RVA 的指令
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
    sections.push({
      name: b.toString('ascii', o, o + 8).replace(/\0+$/, ''),
      vs: b.readUInt32LE(o + 8),
      va: b.readUInt32LE(o + 12),
      rs: b.readUInt32LE(o + 16),
      ro: b.readUInt32LE(o + 20),
    });
  }
  return { b, pe, sections };
}

const [file, addrHex] = process.argv.slice(2);
const target = parseInt(addrHex, 16);
const pe = parsePe(file);
const b = pe.b;

const hits = [];
for (const s of pe.sections) {
  if (!s.name.startsWith('.text') && !s.name.startsWith('.data') && !s.name.startsWith('.rdata')) continue;
  const size = Math.min(s.rs, s.vs);
  for (let i = 0; i + 4 <= size; i++) {
    const off = s.ro + i;
    const rva = s.va + i;
    // 模 32 位的位移：rip 相对寻址的 disp32
    const disp = b.readInt32LE(off);
    // 指令长度未知，粗略扫描：取 disp 后 4 字节为下一条指令的起点候选
    for (const ilen of [3, 4, 5, 6, 7]) {
      const rip = rva + ilen;
      if ((rip + disp) >>> 0 === target) {
        hits.push({ rva, ilen, disp });
        break;
      }
    }
  }
}

hits.sort((a, b2) => a.rva - b2.rva);
console.log(`目标 RVA 0x${target.toString(16).toUpperCase()} 的引用 (${hits.length}):`);
for (const h of hits) {
  console.log(`  RVA 0x${h.rva.toString(16).toUpperCase().padStart(8, '0')}  (disp=0x${(h.disp >>> 0).toString(16)})`);
}
