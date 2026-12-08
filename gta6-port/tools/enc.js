// 用 iced-x86 编码补丁指令，验证字节序列
const { Encoder, Formatter, Instruction, Code, OpKind, Register } = require('iced-x86');

function encode(insts) {
  const enc = new Encoder(64);
  const buf = Buffer.alloc(64);
  const r = enc.encode(buf, 0, insts);
  if (r.code !== 0) throw new Error('encode failed: ' + r.code);
  return [...buf.subarray(0, r.code)].map(x => x.toString(16).padStart(2, '0').toUpperCase());
}

function asm(code, op0, op1, mem) {
  const i = new Instruction();
  i.code = code;
  i.op0_kind = OpKind.Register;
  i.op0_register = op0;
  if (op1 !== undefined) {
    i.op1_kind = OpKind.Register;
    i.op1_register = op1;
  }
  if (mem) {
    i.op1_kind = OpKind.Memory;
    i.memory_base = mem.base || Register.NONE;
    i.memory_index = mem.index || Register.NONE;
    i.memory_index_scale = mem.scale || 1;
    i.memory_displacement64 = BigInt(mem.disp || 0);
    i.memory_size = mem.size || 4;
  }
  return i;
}

// 方案 A: lea eax,[rsi+1] ; push 0x10 ; pop rcx
const a = [
  asm(Code.Lea_r32_rm32, Register.EAX, undefined, { base: Register.RSI, disp: 1, size: 4 }),
  asm(Code.Push_r32, Register.ECX, undefined, undefined),
];
// push imm8 是 Code.Push_imm8，单独构造
const pushImm = new Instruction();
pushImm.code = Code.Push_imm8;
pushImm.op0_kind = OpKind.Immediate8;
pushImm.immediate8 = 0x10;

const planA = [a[0], pushImm, asm(Code.Pop_r64, Register.RCX, undefined, undefined)];
console.log('方案 A (lea eax,[rsi+1]; push 0x10; pop rcx):');
console.log('  ', encode(planA).join(' '));

// 方案 B: inc eax ; mov ecx,0x10  -> 3+5=8 字节, 看能否塞进 7
const planB = [
  asm(Code.Inc_r32, Register.EAX, undefined, undefined),
  asm(Code.Mov_r32_imm32, Register.ECX, undefined, undefined),
];
planB[1].op1_kind = OpKind.Immediate32;
planB[1].immediate32 = 0x10;
console.log('方案 B (inc eax; mov ecx,0x10):');
console.log('  ', encode(planB).join(' '), `(${encode(planB).length} 字节)`);

// 方案 C: lea eax,[rsi+1] + 用 imul rdx,rax,0x190 保持
const planC = [
  asm(Code.Lea_r32_rm32, Register.EAX, undefined, { base: Register.RSI, disp: 1, size: 4 }),
];
console.log('方案 C (仅 lea eax,[rsi+1]):');
console.log('  ', encode(planC).join(' '), `(${encode(planC).length} 字节)`);

// 方案 D: 检查 "xor ecx,ecx; shl ecx,4" 长度
const planD = [
  asm(Code.Xor_r32_r32, Register.ECX, Register.ECX, undefined),
  asm(Code.Shl_r32_imm8, Register.ECX, undefined, undefined),
];
planD[1].op1_kind = OpKind.Immediate8;
planD[1].immediate8 = 4;
console.log('方案 D (xor ecx,ecx; shl ecx,4):');
console.log('  ', encode(planD).join(' '), `(${encode(planD).length} 字节)`);

// 方案 E: 完整 7 字节替换 lea eax,[rsi+1]; xor ecx,ecx; inc ecx*? no
// 检查 lea eax,[rsi+1] + "mov ecx,1" 不行

// 验证 imul rdx,rax,0x190 编码
const imul = asm(Code.Imul_r64_r64_imm32, Register.RDX, Register.RAX, undefined);
imul.op1_kind = OpKind.Immediate32;
imul.immediate32 = 0x190;
console.log('imul rdx,rax,0x190:');
console.log('  ', encode([imul]).join(' '));
