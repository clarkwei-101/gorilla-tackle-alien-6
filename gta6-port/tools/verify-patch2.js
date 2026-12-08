// 构造 0x5B91A35 处的新指令序列并验证
const { Decoder, FastFormatter, Code } = require('iced-x86');

function disasmBytes(bytesArr, startRva, count) {
  const buf = Buffer.alloc(128); buf.fill(0x90);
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
    out.push(`  0x${ins.ip.toString(16).toUpperCase()}  ${hexb.padEnd(22)}  ${fmt.format(ins)}`);
  }
  return out;
}

// 原始 (9 字节 @ 0x5B91A35):
// 39 0D 8D A6 CA 03    cmp dword [rip+0x3CAA68D], ecx
// 73 48               jae 0x5B91A85
// 89 CE               mov esi, ecx
//
// 新序列: add ecx,1 ; cmp dword [rip+disp], ecx ; jae target
// 起点 0x5B91A35
// add ecx,1            83 C1 01              (3 字节) -> 下一条 0x5B91A38
// cmp dword [rip+X],ecx 39 0D xx xx xx xx     (6 字节) -> 下一条 0x5B91A3E
//   rip = 0x5B91A3E, 目标 0x983C0C8  => X = 0x983C0C8 - 0x5B91A3E = 0x3CAA68A
// jae <rel8>           73 45                (2 字节) 目标 = 0x5B91A40 + 0x45 = 0x5B91A85 ✓

const X = 0x983C0C8 - 0x5B91A3E;
console.log('新的 cmp 位移 = 0x' + X.toString(16).toUpperCase());
const disp = Buffer.alloc(4); disp.writeInt32LE(X, 0);
const seq = [0x83, 0xC1, 0x01, 0x39, 0x0D, ...disp, 0x73, 0x45];
console.log('新序列 (' + seq.length + ' 字节): ' + seq.map(x => x.toString(16).padStart(2, '0').toUpperCase()).join(' '));
console.log('原序列 (9 字节):       39 0D 8D A6 CA 03 73 48 89 CE');
console.log('');
console.log('解码验证:');
console.log(disasmBytes(seq, 0x5B91A35, 6).join('\n'));
