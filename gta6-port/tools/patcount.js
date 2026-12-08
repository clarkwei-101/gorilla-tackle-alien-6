// 检查字节模式在 PE 的可执行段中出现多少次
// 用法: node patcount.js <file> "89 F0 B9 10 00 00 00"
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
      vs: b.readUInt32LE(o + 8), va: b.readUInt32LE(o + 12),
      rs: b.readUInt32LE(o + 16), ro: b.readUInt32LE(o + 20),
      characteristics: b.readUInt32LE(o + 36),
    });
  }
  return { b, sections };
}

const SCN_MEM_EXECUTE = 0x20000000;

function pattern(text) {
  return text.trim().split(/\s+/).map(t => (t === '??' ? null : parseInt(t, 16)));
}

function findAll(pat, bytes, limit) {
  const out = [];
  const lead = pat.findIndex(x => x !== null);
  if (lead < 0) return out;
  for (let i = 0; i + pat.length <= bytes.length && out.length < limit; i++) {
    if (bytes[i + lead] !== pat[lead]) continue;
    let ok = true;
    for (let j = 0; j < pat.length; j++) {
      if (pat[j] !== null && bytes[i + j] !== pat[j]) { ok = false; break; }
    }
    if (ok) out.push(i);
  }
  return out;
}

const [file, ...rest] = process.argv.slice(2);
const text = rest.join(' ');
const pe = parsePe(file);
const pat = pattern(text);
const hits = [];
for (const s of pe.sections) {
  if (!(s.characteristics & SCN_MEM_EXECUTE)) continue;
  const span = Math.max(s.vs, s.rs);
  const bytes = pe.b.subarray(s.ro, s.ro + s.rs);
  for (const off of findAll(pat, bytes, 10)) hits.push([s.name, s.va + off]);
}
console.log(`模式 [${text}]  -> ${hits.length} 处`);
for (const [sec, rva] of hits.slice(0, 12)) console.log(`  0x${rva.toString(16).toUpperCase().padStart(8, '0')}  (${sec})`);
