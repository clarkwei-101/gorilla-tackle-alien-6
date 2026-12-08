// 找出真正的开发者断言陷阱: 短条件跳转跳过 int3, 且 int3 后不是填充
// 用法: node asserts2.js <exe>
const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);
const pe = b.readUInt32LE(0x3c);
const n = b.readUInt16LE(pe + 6);
const os = b.readUInt16LE(pe + 0x14);
const ss = pe + 0x18 + os;
const secs = [];
for (let i = 0; i < n; i++) {
  const o = ss + i * 40;
  secs.push({
    name: b.toString('ascii', o, o + 8).replace(/\0+$/, ''),
    vs: b.readUInt32LE(o + 8), va: b.readUInt32LE(o + 12),
    rs: b.readUInt32LE(o + 16), ro: b.readUInt32LE(o + 20),
    ch: b.readUInt32LE(o + 36),
  });
}
const EXEC = 0x20000000;
const rvaToOff = (rva) => {
  for (const s of secs) if (rva >= s.va && rva < s.va + Math.max(s.vs, s.rs)) return s.ro + (rva - s.va);
  return -1;
};

const hits = [];
for (const s of secs) {
  if (!(s.ch & EXEC)) continue;
  const start = s.ro, end = s.ro + s.rs;
  for (let i = start; i < end - 8; i++) {
    const op = b[i];
    // jcc rel8 (0x70..0x7F) 跳过 int3: jcc +N; int3
    if (op >= 0x70 && op <= 0x7F && b[i + 2] === 0xCC) {
      const disp = b[i + 1] < 0x80 ? b[i + 1] : b[i + 1] - 256;
      // 目标在 int3 之后 (跳过陷阱) 且 int3 后紧跟的不是填充
      if (disp >= 1 && b[i + 3] !== 0xCC) {
        const rva = s.va + (i - s.ro);
        hits.push({ rva: rva + 2, op: op.toString(16), disp,
          ctx: [...b.subarray(Math.max(start,i-10), Math.min(end,i+10))].map(x=>x.toString(16).padStart(2,'0')).join(' ') });
      }
    }
  }
}
hits.sort((a,b)=>a.rva-b.rva);
console.log(`找到 ${hits.length} 处候选断言陷阱:`);
for (const h of hits) console.log(`  RVA 0x${h.rva.toString(16).toUpperCase().padStart(8,'0')}  j${h.op} +${h.disp}   ${h.ctx}`);
