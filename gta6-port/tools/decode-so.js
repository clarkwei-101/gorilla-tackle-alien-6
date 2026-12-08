// 解码标题传给 CreateStateObject (设备方法 0x218) 的描述
// 用法: node decode-so.js <exe> <hexWord0> <hexWord1> ...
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
const IMAGE = 0x140000000n;
function hex(n) { return '0x' + n.toString(16).toUpperCase().padStart(16, '0'); }

const words = process.argv.slice(3).map(s => BigInt('0x' + s.trim()));
console.log(`描述的 ${words.length} 个 64 位字:`);
words.forEach((w, i) => console.log(`  [${i.toString().padStart(2)}] ${hex(w)}`));

console.log('\n逐字解释:');
words.forEach((w, i) => {
  let note = '';
  if (w >= IMAGE && w < IMAGE + 0x20000000n) {
    const rva = Number(w - IMAGE);
    const o = rva2off(rva);
    if (o >= 0) {
      let e = o;
      while (e < b.length && e < o + 160 && b[e] !== 0) e++;
      const s = b.toString('latin1', o, e);
      if (/^[\x20-\x7e]{2,}$/.test(s)) note = `  -> 映像内字符串 "${s}"`;
      else note = `  -> 映像内 RVA 0x${rva.toString(16).toUpperCase()}`;
    } else note = '  -> 映像内 (无文件字节)';
  } else if (w >= 0x10000000000n) {
    note = '  -> 堆地址 (标题自己的内存)';
  } else if (w < 0x10000n) {
    note = `  -> 小整数 (${w})`;
  } else {
    note = '  -> 其它';
  }
  console.log(`  [${i.toString().padStart(2)}] ${hex(w)}${note}`);
});

// 猜测结构: D3D12_STATE_OBJECT_DESC { NodeMask(u64?), Type, pSubobjects, NumSubobjects, pRaytracingPipelineConfig }
console.log('\n按 D3D12_STATE_OBJECT_DESC 猜测:');
console.log(`  NodeMask/Type 区   : ${hex(words[0])}  ${hex(words[1])}`);
console.log(`  pSubobjects        : ${hex(words[2])}  (count 候选 ${words[3]})`);
