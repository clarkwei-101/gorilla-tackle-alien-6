// PE 工具库: 解析段表, RVA<->文件偏移, 反汇编 (用 capstone 若有)
// 用法: node petool.js <exe> secs
//       node petool.js <exe> peek <rva> [before] [after]
//       node petool.js <exe> find <rva> <radius>
const fs = require('fs');

function parsePe(file) {
  const b = fs.readFileSync(file);
  const pe = b.readUInt32LE(0x3c);
  const n = b.readUInt16LE(pe + 6);
  const os = b.readUInt16LE(pe + 0x14);   // SizeOfOptionalHeader
  const magic = b.readUInt16LE(pe + 0x18);
  const is64 = magic === 0x20b;
  const imageBase = is64 ? b.readBigUInt64LE(pe + 0x30) : BigInt(b.readUInt32LE(pe + 0x1c));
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
  return { b, pe, sections, imageBase, is64 };
}

function rvaToOff(pe, rva) {
  for (const s of pe.sections) {
    const span = Math.max(s.vs, s.rs);
    if (rva >= s.va && rva < s.va + span) return s.ro + (rva - s.va);
  }
  return -1;
}

function dump(pe, rva, before, after) {
  const off = rvaToOff(pe, rva);
  if (off < 0) { console.error(`RVA 0x${rva.toString(16)} 不在文件内`); return; }
  const start = Math.max(0, off - before);
  const end = Math.min(pe.b.length, off + after);
  for (let i = start; i < end; i += 16) {
    const chunk = pe.b.subarray(i, Math.min(i + 16, end));
    const hex = [...chunk].map(x => x.toString(16).padStart(2, '0')).join(' ');
    const asc = [...chunk].map(x => (x >= 32 && x < 127) ? String.fromCharCode(x) : '.').join('');
    const r = rva - before + (i - start);
    const mark = (r === rva) ? '  <<< 目标' : '';
    console.log(`0x${r.toString(16).toUpperCase().padStart(8,'0')}  ${hex.padEnd(47)}  ${asc}${mark}`);
  }
  const sec = pe.sections.find(s => rva >= s.va && rva < s.va + Math.max(s.vs, s.rs));
  console.log(`\n段: ${sec ? sec.name : '?'}  RVA=0x${rva.toString(16).toUpperCase()}  文件偏移=0x${off.toString(16).toUpperCase()}`);
}

function findInt3(pe, center, radius) {
  const off = rvaToOff(pe, center);
  if (off < 0) { console.error('RVA 不在文件内'); return; }
  const lo = Math.max(0, off - radius), hi = Math.min(pe.b.length, off + radius);
  const hits = [];
  for (let i = lo; i < hi; i++) if (pe.b[i] === 0xCC) hits.push(center - (off - i));
  console.log(`半径 ${radius} 内 int3 (0xCC): ${hits.length} 个`);
  for (const h of hits) console.log(`  RVA 0x${h.toString(16).toUpperCase()}`);
}

const [file, cmd, ...rest] = process.argv.slice(2);
const pe = parsePe(file);
if (cmd === 'secs') {
  console.log(`ImageBase = 0x${pe.imageBase.toString(16)}  (${pe.is64 ? 'PE32+' : 'PE32'})`);
  for (const s of pe.sections)
    console.log(`${s.name.padEnd(10)} VA=0x${s.va.toString(16).padStart(8,'0')} VS=0x${s.vs.toString(16).padStart(8,'0')} Raw=0x${s.ro.toString(16).padStart(8,'0')}+0x${s.rs.toString(16).padStart(8,'0')}`);
} else if (cmd === 'peek') {
  dump(pe, parseInt(rest[0], 16), parseInt(rest[1] || '40', 16), parseInt(rest[2] || '40', 16));
} else if (cmd === 'find') {
  findInt3(pe, parseInt(rest[0], 16), parseInt(rest[1] || '1000', 16));
} else if (cmd === 'off') {
  console.log('0x' + rvaToOff(pe, parseInt(rest[0], 16)).toString(16));
}
