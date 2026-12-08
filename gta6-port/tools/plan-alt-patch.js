// 寻找一个只需改 2-3 个具体字节、且不涉及 RIP 位移的补丁点
//
// 目标 (在 0x5B91A30 内):
//   (a) count==0 时也要分配  -> 需要绕过 "cmp [count],ecx; jae" 的提前返回
//   (b) 分配尺寸 = (count+1) * 0x190  -> imul rdx,rax,190h  的 rax 要 +1
//
// 观察: 0x5B91A3B  "73 48" = jae +0x48
//       改成 "72 48" = jb  +0x48  -> 分配条件从 "已分配 >= 请求" 变成 "已分配 < 请求"
//       count=0, 已分配=0: 0 < 0 = false -> 不跳 -> 继续分配 ✓ (尺寸为 0, malloc(0))
//       count>0, 已分配=0: 0 < count = true -> 跳? 不, jb 成立就跳!
//
//   jae: 已分配 >= 请求 -> 跳 (跳过分配)
//   jb : 已分配 <  请求 -> 跳
//   两者条件相反, 所以 jb 会在该分配时不跳, 不该分配时跳 —— 完全反了.
//
// 正确的改法是把 jae 的条件反过来, 即 "已分配 > 请求" (strictly greater) 才跳过:
//   jae -> ja :  已分配 > 请求 -> 跳
//   "73 48" -> "77 48"  (ja +0x48)
//   count=0, 已分配=0: 0 > 0 = false -> 不跳 -> 分配 ✓
//   count=N, 已分配=N: N > N = false -> 不跳 -> 重新分配 (每次都重分配, 但只有一次调用点)
//   count=N, 已分配=N+1 (已含哨兵): N+1 > N = true -> 跳 -> 不重复分配 ✓ (很好!)
//
// 于是: 0x5B91A3B 改成 ja 之后, 分配会执行, 尺寸由 imul 决定.
// 再把尺寸改成 (count+1)*0x190.
//
// 尺寸: 0x5B91A67  "48 69 D0 90 01 00 00" = imul rdx,rax,190h  (7 字节)
//       需要 rax = count+1.
//
// 最小改动: 在 0x5B91A4B "89 F0" (mov eax,esi) 后加 inc, 但没空间.
//       改 0x5B91A4B 为 "8D 46 01" (lea eax,[rsi+1], 3 字节) 会多吃 1 字节.
//
// 替代: 把 imul 换成等价但基于 lea 的形式:
//   (count+1)*0x190 = count*0x190 + 0x190
//   "48 69 D0 90 01 00 00" (7 字节) ->
//   "48 8D 14 85 90 01 00 00" = lea rdx,[rax*4+rax*8+rax*16+...]? 不对.
//
//   更简单: 保持 imul, 但把 rax 变成 count+1:
//   rax = esi (count).  我们需要 rax+1.
//   "48 8D 46 01" = lea rax,[rsi+1]  (4 字节: REX.W + 8D /r + modrm + disp8)
//   原本 "89 F0" 是 2 字节, 替换成 4 字节会多 2 字节.
//
//   如果把 "89 F0 B9 10 00 00 00" (7 字节: mov eax,esi; mov ecx,10h) 一起换:
//   新的 7 字节: "48 8D 46 01 B9 10 00 00 00" 是 9 字节. 超了.
//
//   但是! mov ecx,10h (B9 10 00 00 00, 5 字节) 可以用更短的:
//   "B9 10 00 00 00" -> ecx = 0x10.  有没有 3 字节的?
//   "6A 10 59" = push 0x10; pop rcx  (3 字节, 栈平衡)
//   于是: "48 8D 46 01" (4) + "6A 10 59" (3) = 7 字节, 正好!
//
//   lea rax,[rsi+1]; push 0x10; pop rcx
//   栈: push/pop 配对, 调用前 RSP 不变 -> 调用约定不受影响.
//
// 校验编码.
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

const seq = [0x48, 0x8D, 0x46, 0x01, 0x6A, 0x10, 0x59];
console.log('方案 X (7 字节): lea rax,[rsi+1]; push 0x10; pop rcx');
console.log('  ' + seq.map(x => x.toString(16).padStart(2, '0').toUpperCase()).join(' '));
console.log(disasmBytes(seq, 0x5B91A4B, 4).join('\n'));
console.log('');
console.log('原 7 字节: 89 F0 B9 10 00 00 00  (mov eax,esi; mov ecx,10h)');
console.log('');

// 方案 Y: jae -> ja  (1 字节: 73 -> 77)
console.log('方案 Y: 0x5B91A3B "73 48" (jae) -> "77 48" (ja), 1 字节');
console.log('');

// 检查模式唯一性所需: "73 48 89 F0 B9 10 00 00 00" 是否唯一
const fs = require('fs');
const file = process.argv[2];
function parsePe(f) {
  const b = fs.readFileSync(f);
  const pe = b.readUInt32LE(0x3c);
  const n = b.readUInt16LE(pe + 6);
  const os = b.readUInt16LE(pe + 0x14);
  const ss = pe + 0x18 + os;
  const sections = [];
  for (let i = 0; i < n; i++) {
    const o = ss + i * 40;
    sections.push({ name: b.toString('ascii', o, o + 8).replace(/\0+$/, ''), vs: b.readUInt32LE(o + 8), va: b.readUInt32LE(o + 12), rs: b.readUInt32LE(o + 16), ro: b.readUInt32LE(o + 20), ch: b.readUInt32LE(o + 36) });
  }
  return { b, sections };
}
const pe = parsePe(file);
function count(pat, limit) {
  const out = [];
  for (const s of pe.sections) {
    if (!(s.ch & 0x20000000)) continue;
    const bytes = pe.b.subarray(s.ro, s.ro + s.rs);
    const lead = pat.findIndex(x => x !== null);
    for (let i = 0; i + pat.length <= bytes.length && out.length < limit; i++) {
      if (bytes[i + lead] !== pat[lead]) continue;
      let ok = true;
      for (let j = 0; j < pat.length; j++) if (pat[j] !== null && bytes[i + j] !== pat[j]) { ok = false; break; }
      if (ok) out.push(s.va + i);
    }
  }
  return out;
}
const p = t => t.trim().split(/\s+/).map(x => x === '??' ? null : parseInt(x, 16));
for (const pat of [
  "73 ?? 89 F0 B9 10 00 00 00",
  "?? ?? 89 F0 B9 10 00 00 00 48 C7 05 ?? ?? ?? ?? 00 00 00 00 C7 05 ?? ?? ?? ?? 00 00 00 00 48 69 D0 90 01 00 00",
  "39 0D ?? ?? ?? ?? 73 ?? 89 F0 B9 10 00 00 00 48 C7 05 ?? ?? ?? ?? 00 00 00 00 C7 05 ?? ?? ?? ?? 00 00 00 00 48 69 D0 90 01 00 00",
]) {
  const h = count(p(pat), 10);
  console.log(`[${pat}] -> ${h.length} 处: ${h.map(x => '0x' + x.toString(16).toUpperCase()).join(', ')}`);
}
