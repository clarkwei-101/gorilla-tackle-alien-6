// 校验补丁模式在可执行代码段中的唯一性
const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);

function parseSecs() {
  const pe = b.readUInt32LE(0x3c);
  const n = b.readUInt16LE(pe + 6);
  const os = b.readUInt16LE(pe + 0x14);
  const ss = pe + 0x18 + os;
  const secs = [];
  for (let i = 0; i < n; i++) {
    const o = ss + i * 40;
    const chars = b.readUInt32LE(o + 36);
    secs.push({
      name: b.toString('ascii', o, o + 8).replace(/\0+$/, ''),
      va: b.readUInt32LE(o + 12), vs: b.readUInt32LE(o + 8),
      rawSize: b.readUInt32LE(o + 16), rawOff: b.readUInt32LE(o + 20),
      exec: (chars & 0x20000000) !== 0,
    });
  }
  return secs;
}
const SECS = parseSecs();

function hex(n, w = 8) { return '0x' + n.toString(16).toUpperCase().padStart(w, '0'); }
function offToRva(off) {
  for (const s of SECS) if (off >= s.rawOff && off < s.rawOff + s.rawSize) return s.va + (off - s.rawOff);
  return -1;
}

function findPattern(patHex, inExecOnly = true) {
  const pat = patHex.split(/\s+/).map(t => (t === '??' ? null : parseInt(t, 16)));
  const hits = [];
  for (const s of SECS) {
    if (inExecOnly && !s.exec) continue;
    const end = Math.min(s.rawOff + s.rawSize, b.length);
    outer:
    for (let i = s.rawOff; i + pat.length <= end; i++) {
      for (let k = 0; k < pat.length; k++) {
        if (pat[k] !== null && b[i + k] !== pat[k]) continue outer;
      }
      hits.push({ rva: offToRva(i), sec: s.name, off: i });
    }
  }
  return hits;
}

const patterns = {
  'assert-trap': '84 C0 75 01 CC 48 83 C4 28 C3',
  'assert-trap-ctx': '84 C0 75 01 CC 48 83 C4 28 C3 CC CC CC CC CC CC 48 83 EC 28',
  'assert-caller': '48 83 EC 28 E8 ?? ?? ?? ?? B0 01 48 83 C4 28 C3',
};

for (const [name, pat] of Object.entries(patterns)) {
  const hits = findPattern(pat, true);
  console.log(`\n=== ${name}: "${pat}" -> ${hits.length} 处 ===`);
  hits.slice(0, 10).forEach(h => console.log(`   ${hex(h.rva)}  (${h.sec})`));
  if (hits.length > 10) console.log(`   ... 还有 ${hits.length - 10} 处`);
}
