// 追踪断言函数里 lea 加载的指针链, 取出被比较的字符串
const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);
const IMAGE = 0x140000000n;

function parseSecs() {
  const pe = b.readUInt32LE(0x3c);
  const n = b.readUInt16LE(pe + 6);
  const os = b.readUInt16LE(pe + 0x14);
  const ss = pe + 0x18 + os;
  const secs = [];
  for (let i = 0; i < n; i++) {
    const o = ss + i * 40;
    secs.push({
      name: b.toString('ascii', o, o + 8).replace(/\0+$/, ''),
      va: b.readUInt32LE(o + 12), vs: b.readUInt32LE(o + 8),
      rawSize: b.readUInt32LE(o + 16), rawOff: b.readUInt32LE(o + 20),
    });
  }
  return secs;
}
const SECS = parseSecs();
function rva2off(rva) {
  for (const s of SECS) {
    if (rva >= s.va && rva < s.va + Math.max(s.vs, s.rawSize)) return s.rawOff + (rva - s.va);
  }
  return -1;
}
function cstr(rva, max = 300) {
  const o = rva2off(rva);
  if (o < 0) return '<越界>';
  let e = o;
  while (e < b.length && e < o + max && b[e] !== 0) e++;
  return b.toString('latin1', o, e);
}

const leas = [0x1DAC6A2, 0x1DAC6B9, 0x1DAC6D0, 0x1DAC6F6, 0x1DAC70D, 0x1DAC724];
for (const L of leas) {
  const o = rva2off(L);
  const disp = b.readInt32LE(o + 3);
  const slotRva = L + 7 + disp;
  const so = rva2off(slotRva);
  let out = `lea @0x${L.toString(16).toUpperCase()} -> slot RVA 0x${slotRva.toString(16).toUpperCase()}`;
  if (so < 0) { console.log(out + '  (槽位不可读)'); continue; }
  const p = b.readBigUInt64LE(so);
  out += ` = ptr 0x${p.toString(16).toUpperCase()}`;
  if (p >= IMAGE) {
    const r = Number(p - IMAGE);
    out += ` (RVA 0x${r.toString(16).toUpperCase()}) -> "${cstr(r)}"`;
  } else {
    out += ' (非映像指针)';
  }
  console.log(out);
}

// 也看看断言函数用到的两个全局指针
console.log('\n--- 断言函数读取的全局 ---');
const globals = [0x1DAC684, 0x1DAC6B2, 0x1DAC6C9, 0x1DAC6DC, 0x1DAC706, 0x1DAC71D];
for (const G of globals) {
  const o = rva2off(G);
  const disp = b.readInt32LE(o + 3);
  const slot = G + 7 + disp;
  const so = rva2off(slot);
  if (so < 0) { console.log(`0x${G.toString(16)}: 槽位不可读`); continue; }
  const p = b.readBigUInt64LE(so);
  console.log(`mov rcx,[rip+..] @0x${G.toString(16)} -> slot 0x${slot.toString(16)} = 0x${p.toString(16)}`);
}
