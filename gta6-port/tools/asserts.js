// 找出 .text 里所有 "短跳转 + int3" 的开发者断言模式
// 用法: node asserts.js <exe>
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
  for (let i = start; i < end - 2; i++) {
    const op = b[i];
    // 短跳转 (0x70..0x7F) 后跟 int3, 且目标在函数体内
    if (op >= 0x70 && op <= 0x7F && b[i + 2] === 0xCC) {
      const disp = b[i + 1] < 0x80 ? b[i + 1] : b[i + 1] - 256;
      // 只保留短距离的 (跳到函数尾部的 return 附近), 排除 int3 填充
      if (disp < 0 && disp > -0x40) {
        const rva = s.va + (i - s.ro);
        hits.push({ rva: rva + 2, kind: 'jcc+int3', disp,
          ctx: [...b.subarray(Math.max(start,i-8), Math.min(end,i+8))].map(x=>x.toString(16).padStart(2,'0')).join(' ') });
      }
    }
    // test al,al; jne+1; int3   => 84 C0 75 01 CC
    if (b[i] === 0x84 && b[i+1] === 0xC0 && b[i+2] === 0x75 && b[i+3] === 0x01 && b[i+4] === 0xCC) {
      const rva = s.va + (i - s.ro);
      hits.push({ rva: rva + 4, kind: 'test+jne1+int3', ctx: [...b.subarray(i, i+9)].map(x=>x.toString(16).padStart(2,'0')).join(' ') });
    }
  }
}
hits.sort((a,b)=>a.rva-b.rva);
console.log(`找到 ${hits.length} 处断言模式:`);
for (const h of hits) console.log(`  RVA 0x${h.rva.toString(16).toUpperCase().padStart(8,'0')}  ${h.kind.padEnd(18)} ${h.ctx}`);
