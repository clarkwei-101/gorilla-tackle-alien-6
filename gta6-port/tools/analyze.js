// GTA6 (GTAO-like Xbox title) 静态分析工具
// 用法: node analyze.js <exe路径> <子命令> [参数...]
const fs = require('fs');

const exePath = process.argv[2];
const cmd = process.argv[3];
const buf = fs.readFileSync(exePath);

// --- PE 解析 ---
function parsePE() {
  const peOff = buf.readUInt32LE(0x3c);
  const numSec = buf.readUInt16LE(peOff + 6);
  const optSize = buf.readUInt16LE(peOff + 0x14);
  const secStart = peOff + 0x18 + optSize;
  const secs = [];
  for (let i = 0; i < numSec; i++) {
    const o = secStart + i * 40;
    const name = buf.toString('ascii', o, o + 8).replace(/\0+$/, '');
    secs.push({
      name,
      vs: buf.readUInt32LE(o + 8),
      va: buf.readUInt32LE(o + 12),
      rawSize: buf.readUInt32LE(o + 16),
      rawOff: buf.readUInt32LE(o + 20),
    });
  }
  const imageBase = buf.readBigUInt64LE(peOff + 0x18 + 24);
  return { peOff, numSec, secs, imageBase };
}
const PE = parsePE();

function rvaToOff(rva) {
  for (const s of PE.secs) {
    const span = Math.max(s.vs, s.rawSize);
    if (rva >= s.va && rva < s.va + span) return s.rawOff + (rva - s.va);
  }
  return -1;
}
function offToRva(off) {
  for (const s of PE.secs) {
    if (off >= s.rawOff && off < s.rawOff + s.rawSize) return s.va + (off - s.rawOff);
  }
  return -1;
}
function hex(n, w = 8) { return '0x' + n.toString(16).toUpperCase().padStart(w, '0'); }
function cstr(off, max = 400) {
  if (off < 0 || off >= buf.length) return '<越界>';
  let e = off;
  while (e < buf.length && e < off + max && buf[e] !== 0) e++;
  return buf.toString('latin1', off, e);
}
function dump(rva, len = 0x60, before = 0) {
  const o = rvaToOff(rva);
  if (o < 0) return 'RVA 不在文件内';
  const lines = [];
  for (let i = 0; i < len; i += 16) {
    const off = o - before + i;
    const r = offToRva(off);
    const chunk = buf.subarray(off, off + 16);
    const h = [...chunk].map(b => b.toString(16).padStart(2, '0')).join(' ');
    lines.push(`${hex(r)}: ${h}`);
  }
  return lines.join('\n');
}

const cmds = {
  // 反汇编 x86-64 (简易，仅覆盖常用指令)
  disasm(rvaStr) {
    const rva = parseInt(rvaStr, 16);
    const o = rvaToOff(rva);
    let i = o;
    const end = o + 0x200;
    const lines = [];
    while (i < end) {
      const cur = offToRva(i);
      let s = buf[i];
      let txt = '';
      let len = 1;
      if (s === 0xcc) { txt = 'int3'; len = 1; }
      else if (s === 0xc3) { txt = 'ret'; len = 1; }
      else if (s === 0xe8) { const d = buf.readInt32LE(i + 1); txt = `call ${hex(cur + 5 + d)}`; len = 5; }
      else if (s === 0xe9) { const d = buf.readInt32LE(i + 1); txt = `jmp ${hex(cur + 5 + d)}`; len = 5; }
      else if (s === 0xeb) { const d = buf.readInt8(i + 1); txt = `jmp short ${hex(cur + 2 + d)}`; len = 2; }
      else if (s === 0x0f) {
        const s2 = buf[i + 1];
        if (s2 >= 0x80 && s2 <= 0x8f) { const d = buf.readInt32LE(i + 2); txt = `jcc ${hex(cur + 6 + d)}`; len = 6; }
        else { txt = `0f ${s2.toString(16).padStart(2, '0')} ...`; len = 2; }
      } else if (s >= 0x70 && s <= 0x7f) { const d = buf.readInt8(i + 1); txt = `jcc short ${hex(cur + 2 + d)}`; len = 2; }
      else if (s === 0x48 || s === 0x4c || s === 0x49 || s === 0x4d) {
        // REX 前缀
        const rex = s; let p = i + 1; let op = buf[p]; p++;
        let modrm = buf[p]; p++;
        const mod = modrm >> 6, reg = (modrm >> 3) & 7, rm = modrm & 7;
        const R = (rex >> 2) & 1, X = (rex >> 1) & 1, B = rex & 1;
        const regs = ['rax', 'rcx', 'rdx', 'rbx', 'rsp', 'rbp', 'rsi', 'rdi'];
        const r8 = ['r8', 'r9', 'r10', 'r11', 'r12', 'r13', 'r14', 'r15'];
        const rn = n => (n < 8 ? regs[n] : r8[n - 8 + R * 0]);
        const rr = n => (n >= 8 ? r8[n - 8] : regs[n]);
        // 处理 modrm 后缀
        let sib = null, disp = 0, hasDisp = false;
        if (mod === 3) { /* 寄存器模式 */ }
        else {
          if (rm === 4) { sib = buf[p]; p++; const base = (sib & 7) + B * 8; const idx = ((sib >> 3) & 7) + X * 8; if ((sib & 7) === 5 && mod === 0) { disp = buf.readInt32LE(p); p += 4; hasDisp = true; } txt = `[${rr(base)}${sib & 7 === 4 ? '' : ''}]`; }
          else if (rm === 5 && mod === 0) { disp = buf.readInt32LE(p); p += 4; hasDisp = true; }
          else if (mod === 1) { disp = buf.readInt8(p); p += 1; hasDisp = true; }
          else if (mod === 2) { disp = buf.readInt32LE(p); p += 4; hasDisp = true; }
        }
        const opcodes = {
          0x89: 'mov', 0x8b: 'mov', 0x8d: 'lea', 0x81: 'add/sbb/and/sub/xor/cmp', 0x83: 'add/sbb/and/sub/xor/cmp imm8',
          0x3b: 'cmp', 0x39: 'cmp', 0x85: 'test', 0xc7: 'mov imm32', 0x01: 'add', 0x29: 'sub', 0x09: 'or', 0x31: 'xor',
          0xff: 'call/jmp/push', 0x50: 'push', 0x58: 'pop', 0x8f: 'pop', 0x0f: 'nop', 0x90: 'nop',
          0xa8: 'test al,imm8', 0xa9: 'test eax,imm32', 0x63: 'movsxd', 0x69: 'imul', 0x6b: 'imul',
          0x88: 'mov', 0xc6: 'mov byte', 0xc7: 'mov', 0x21: 'and', 0x09: 'or',
        };
        const opn = opcodes[op] || `op${op.toString(16)}`;
        let operand = '';
        if (op === 0x8b) operand = `${rr(reg)}, ${txt}`;
        else if (op === 0x89) operand = `${txt}, ${rr(reg)}`;
        else if (op === 0x8d) operand = `${rr(reg)}, ${txt}`;
        else if (op === 0x81 || op === 0x83) { const imm = op === 0x83 ? buf.readInt8(p) : buf.readInt32LE(p); p += op === 0x83 ? 1 : 4; operand = `${txt}, ${imm}`; }
        else if (op === 0xc7) { const imm = buf.readInt32LE(p); p += 4; operand = `${txt}, ${hex(imm >>> 0)}`; }
        else if (op === 0x3b || op === 0x39) operand = `${rr(reg)}, ${txt}`;
        else if (op === 0x85) operand = `${txt}, ${rr(reg)}`;
        else if (op === 0xff) { const sub = modrm & 7; if (sub === 2) { const d = buf.readInt32LE(p); p += 4; operand = `call ${hex(cur + p - o + d)}`; } else if (sub === 4) { const d = buf.readInt32LE(p); p += 4; operand = `jmp ${hex(cur + p - o + d)}`; } else operand = txt; }
        else if (op === 0x50 || op === 0x58) operand = rr(reg);
        else operand = txt;
        txt = `${opn} ${operand}`.trim();
        len = p - i;
      } else if (s === 0x31) { txt = 'xor ...'; len = 2; }
      else { txt = `db ${hex(s, 2)}`; len = 1; }
      lines.push(`${hex(cur)}: ${buf.subarray(i, i + len).toString('hex').match(/../g).join(' ').padEnd(24)} ; ${txt}`);
      i += len;
      if (/^ret|^int3/.test(txt)) break;
    }
    return lines.join('\n');
  },

  // 查找 call rel32 指向目标 RVA 的所有调用点
  callers(targetStr) {
    const target = parseInt(targetStr, 16);
    const hits = [];
    const text = buf.subarray(0, PE.secs[0].rawOff + PE.secs[0].rawSize);
    for (let i = 0; i < text.length - 5; i++) {
      if (text[i] === 0xe8) {
        const d = text.readInt32LE(i + 1);
        const callerRva = offToRva(i);
        if (callerRva + 5 + d === target) hits.push(callerRva);
      }
    }
    return hits.length ? hits.map(h => hex(h)).join('\n') : '(无)';
  },

  // 查找所有 int3 (0xCC) 的 RVA (排除连续填充)
  int3s() {
    const out = [];
    for (const s of PE.secs) {
      if (!s.name.startsWith('.text')) continue;
      for (let o = s.rawOff; o < s.rawOff + s.rawSize; o++) {
        if (buf[o] === 0xcc && (o + 1 >= buf.length || buf[o + 1] !== 0xcc)) {
          out.push(offToRva(o));
        }
      }
    }
    return out.length ? out.map(h => hex(h)).join('\n') : '(无)';
  },

  // 读取 RVA 处字节
  bytes(rvaStr) {
    const rva = parseInt(rvaStr, 16);
    const o = rvaToOff(rva);
    return o < 0 ? '越界' : buf.subarray(o, o + 64).toString('hex').match(/../g).join(' ');
  },

  // 在 .rdata 中搜索字符串
  strings(pat) {
    const out = [];
    for (const s of PE.secs) {
      if (s.name !== '.rdata' && s.name !== '.data') continue;
      const chunk = buf.subarray(s.rawOff, s.rawOff + s.rawSize);
      let idx = 0;
      while ((idx = chunk.indexOf(pat, idx)) >= 0) {
        let e = idx;
        while (e < chunk.length && chunk[e] !== 0) e++;
        const str = chunk.toString('latin1', idx, e);
        if (str.length >= pat.length) out.push(`${hex(offToRva(s.rawOff + idx))}  "${str}"`);
        idx = e + 1;
      }
    }
    return out.slice(0, 200).join('\n') || '(未找到)';
  },

  // 查找引用某 RVA 的 lea/mov rip-relative
  refs(targetStr) {
    const target = parseInt(targetStr, 16);
    const out = [];
    for (const s of PE.secs) {
      if (!s.name.startsWith('.text')) continue;
      for (let o = s.rawOff; o < s.rawOff + s.rawSize - 6; o++) {
        // REX + 8D/05/0D/15 (lea) 或 8B (mov) 配 rip-relative modrm (mod=00, rm=101)
        const rex = buf[o];
        if (rex !== 0x48 && rex !== 0x4c) continue;
        const op = buf[o + 1];
        if (op !== 0x8d && op !== 0x8b) continue;
        const modrm = buf[o + 2];
        if ((modrm & 0xc7) !== 0x05) continue; // mod=00, rm=101 -> RIP relative
        const disp = buf.readInt32LE(o + 3);
        const cur = offToRva(o);
        const insLen = 7;
        if (cur + insLen + disp === target) out.push(cur);
      }
    }
    return out.length ? out.map(h => hex(h)).join('\n') : '(无)';
  },

  // 列出所有节
  secs() {
    return PE.secs.map(s => `${s.name.padEnd(10)} VA=${hex(s.va)} VS=${hex(s.vs)} Raw=${hex(s.rawOff)}+${hex(s.rawSize)}`).join('\n');
  },
};

const arg = process.argv[4];
if (!cmds[cmd]) {
  console.log('可用子命令:', Object.keys(cmds).join(', '));
  process.exit(1);
}
console.log(cmds[cmd](arg));
