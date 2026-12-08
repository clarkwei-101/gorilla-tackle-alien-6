// 反汇编工具: 用 iced-x86 解码 RVA 处的 x86-64 指令
// 用法: node disasm.js <exe> <rva> [count]
const fs = require('fs');
const { Decoder, FastFormatter, Code } = require('iced-x86');

function parsePe(file) {
  const b = fs.readFileSync(file);
  const pe = b.readUInt32LE(0x3c);
  const n = b.readUInt16LE(pe + 6);
  const os = b.readUInt16LE(pe + 0x14);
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

const [file, rvaHex, countHex] = process.argv.slice(2);
const pe = parsePe(file);
const rva = parseInt(rvaHex, 16);
const count = parseInt(countHex || '24', 16);
const off = rvaToOff(pe, rva);
if (off < 0) { console.error('RVA 不在文件内'); process.exit(1); }

const bytes = pe.b.subarray(off, off + 2048);
const decoder = new Decoder(64, bytes);
decoder.ip = BigInt(rva);
const fmt = new FastFormatter();

let i = 0;
while (i < count) {
  const ins = decoder.decode();
  if (!ins) break;
  if (ins.code === Code.INVALID) {
    // 无法解码（多半是 int3 填充）：跳过这个字节继续
    decoder.ip = BigInt(Number(decoder.ip) + 1);
    decoder.position = Number(decoder.ip) - rva;
    continue;
  }
  i++;
  const mark = ins.ip === BigInt(rva) ? '  <<< 目标' : '';
  const base = Number(ins.ip - BigInt(rva));
  const hexb = [...bytes.subarray(base, base + ins.len)]
    .map(x => x.toString(16).padStart(2, '0')).join(' ');
  console.log(`0x${ins.ip.toString(16).toUpperCase().padStart(8, '0')}  ${hexb.padEnd(24)}  ${fmt.format(ins)}${mark}`);
}

const sec = pe.sections.find(s => rva >= s.va && rva < s.va + Math.max(s.vs, s.rs));
console.log(`\n段: ${sec ? sec.name : '?'}  RVA=0x${rva.toString(16).toUpperCase()}  文件偏移=0x${off.toString(16).toUpperCase()}`);
