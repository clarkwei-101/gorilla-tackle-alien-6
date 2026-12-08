// 构造 0x5B91A35 起的单块补丁 (同时改比较与分配尺寸) 并验证
const { Decoder, FastFormatter, Code } = require('iced-x86');

function disasmBytes(bytesArr, startRva, count) {
  const buf = Buffer.alloc(160); buf.fill(0x90);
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
    out.push(`  0x${ins.ip.toString(16).toUpperCase()}  ${hexb.padEnd(24)}  ${fmt.format(ins)}`);
  }
  return out;
}

const COUNT = 0x983C0C8;   // 全局: 桶数
const TABLE = 0x983C0D0;   // 全局: 表指针
const START = 0x5B91A35;

// 布局:
//  0x5B91A35  add ecx, 1                       83 C1 01                      (3)
//  0x5B91A38  cmp dword [rip+d], ecx            39 0D <d32>                   (6)  d = COUNT-0x5B91A3E
//  0x5B91A3E  jae 0x5B91A85                     73 <rel8>                     (2)
//  0x5B91A40  mov esi, ecx                      89 CE                         (2)
//  0x5B91A42  mov rcx, qword ptr [rip+d]        48 8B 0D <d32>                (7)  d = TABLE-0x5B91A49
//  0x5B91A49  test rcx, rcx                     48 85 C9                      (3)
//  0x5B91A4C  jne 0x5B91A8B                     75 <rel8>                     (2)
//  0x5B91A4E  inc eax                           FF C0                         (2)  <<< 尺寸 +1 桶
//  0x5B91A50  mov ecx, 10h                      B9 10 00 00 00                (5)
//  0x5B91A55  mov qword ptr [rip+d], 0          48 C7 05 <d32> 00000000       (11)
//  0x5B91A60  mov dword ptr [rip+d], 0          C7 05 <d32> 00000000          (10)
//  0x5B91A6A  imul rdx, rax, 190h               48 69 D0 90 01 00 00         (7)

const d1 = COUNT - 0x5B91A3E;
const d2 = TABLE - 0x5B91A49;
const d3 = TABLE - 0x5B91A60;   // rip after mov qword ptr [rip+d]  (指令 11 字节: 0x5B91A55..0x5B91A5F)
const d4 = COUNT - 0x5B91A6A;   // rip after mov dword ptr [rip+d]  (指令 10 字节: 0x5B91A60..0x5B91A69)

console.log('displacements:');
console.log('  cmp count  d = 0x' + d1.toString(16).toUpperCase());
console.log('  mov rcx tbl d = 0x' + d2.toString(16).toUpperCase());
console.log('  mov [tbl]=0 d = 0x' + d3.toString(16).toUpperCase());
console.log('  mov [cnt]=0 d = 0x' + d4.toString(16).toUpperCase());
console.log('');

// 相对跳转
const jaeTarget = 0x5B91A85;
const jaeAt = 0x5B91A3E;
const jaeRel = jaeTarget - (jaeAt + 2);
const jneTarget = 0x5B91A8B;
const jneAt = 0x5B91A4C;
const jneRel = jneTarget - (jneAt + 2);
console.log('jae rel8 = 0x' + jaeRel.toString(16), '-> target 0x' + (jaeAt + 2 + jaeRel).toString(16).toUpperCase());
console.log('jne rel8 = 0x' + jneRel.toString(16), '-> target 0x' + (jneAt + 2 + jneRel).toString(16).toUpperCase());
console.log('');

const d32 = v => { const b = Buffer.alloc(4); b.writeInt32LE(v, 0); return [...b]; };

const seq = [
  0x83, 0xC1, 0x01,                    // add ecx, 1
  0x39, 0x0D, ...d32(d1),              // cmp dword [rip+d1], ecx
  0x73, jaeRel,                        // jae 0x5B91A85
  0x89, 0xCE,                          // mov esi, ecx
  0x48, 0x8B, 0x0D, ...d32(d2),        // mov rcx, qword ptr [rip+d2]
  0x48, 0x85, 0xC9,                    // test rcx, rcx
  0x75, jneRel,                        // jne 0x5B91A8B
  0xFF, 0xC0,                          // inc eax          <<< 尺寸 +1
  0xB9, 0x10, 0x00, 0x00, 0x00,        // mov ecx, 10h
  0x48, 0xC7, 0x05, ...d32(d3), 0, 0, 0, 0,   // mov qword ptr [rip+d3], 0
  0xC7, 0x05, ...d32(d4), 0, 0, 0, 0,          // mov dword ptr [rip+d4], 0
  0x48, 0x69, 0xD0, 0x90, 0x01, 0x00, 0x00,   // imul rdx, rax, 190h
];

console.log('新块 (' + seq.length + ' 字节):');
console.log('  ' + seq.map(x => x.toString(16).padStart(2, '0').toUpperCase()).join(' '));
console.log('');
console.log('原块 (35 字节):');
console.log('  39 0D 8D A6 CA 03 73 48 89 CE 48 8B 0D 8A A6 CA 03 48 85 C9 75 40 89 F0 B9 10 00 00 00 48 C7 05 73 A6 CA 03 00 00 00 00 C7 05 61 A6 CA 03 00 00 00 00 48 69');
console.log('');
console.log('解码验证:');
console.log(disasmBytes(seq, START, 14).join('\n'));
