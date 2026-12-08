// 验证候选补丁字节: 用 iced-x86 解码 (buffer 方式)
const { Decoder, FastFormatter, Code } = require('iced-x86');

function disasmBytes(bytesArr, startRva, count) {
  const buf = Buffer.alloc(64);
  buf.fill(0x90);
  Buffer.from(bytesArr).copy(buf, 0);
  const decoder = new Decoder(64, buf);
  decoder.ip = BigInt(startRva);
  const fmt = new FastFormatter();
  let i = 0; const out = [];
  while (i < count) {
    const ins = decoder.decode();
    if (!ins) break;
    if (ins.code === Code.INVALID) break;
    i++;
    const base = Number(ins.ip - BigInt(startRva));
    const hexb = [...buf.subarray(base, base + ins.len)].map(x => x.toString(16).padStart(2, '0')).join(' ');
    out.push(`  0x${ins.ip.toString(16).toUpperCase()}  ${hexb.padEnd(20)}  ${fmt.format(ins)}`);
  }
  return out;
}

const hex = s => [...s.trim().split(/\s+/)].map(x => parseInt(x, 16));

const candidates = [
  { name: 'A: lea eax,[rsi+1]; push 0x10; pop rcx', bytes: '8D 46 01 6A 10 59' },
  { name: 'B: lea eax,[rsi+1]; xor ecx,ecx; shl ecx,4', bytes: '8D 46 01 31 C9 C1 E1 04' },
  { name: 'C: lea eax,[rsi+1] 单独', bytes: '8D 46 01' },
  { name: 'D: inc eax; mov ecx,0x10', bytes: 'FF C0 B9 10 00 00 00' },
  { name: 'E: lea eax,[rsi+1]; mov ecx,0x10(5B)', bytes: '8D 46 01 B9 10 00 00 00' },
];

for (const c of candidates) {
  const b = hex(c.bytes);
  console.log(`${c.name}  [${c.bytes}]  (${b.length} 字节)`);
  console.log(disasmBytes(b, 0x5B91A4B, 8).join('\n'));
  console.log('');
}
