// Disassemble the fixup's bytes as the loader places them, to check them by eye.
const fs = require('fs');
const CAVE = 0x5f40966;
const CALL = 0x1da5856;
const BACK = 0x1da585b;

const b = [];
const push = (...bytes) => b.push(...bytes);
const rel = (from, to) => {
  const d = (to - from) | 0;
  return [d & 0xff, (d >> 8) & 0xff, (d >> 16) & 0xff, (d >> 24) & 0xff];
};
// sub rsp, 20h
push(0x48, 0x83, 0xec, 0x20);
// xor eax, eax
push(0x31, 0xc0);
// mov [rsp], rax
push(0x48, 0x89, 0x04, 0x24);
// mov [rsp+8h], rax
push(0x48, 0x89, 0x44, 0x24, 0x08);
// lea rdx, [rsp]
push(0x48, 0x8d, 0x14, 0x24);
// mov rax, [rip+disp32]
push(0x48, 0x8b, 0x05, ...rel(CAVE + b.length + 4, 0x983c0c8));
// imul rax, rax, 190h
push(0x48, 0x69, 0xc0, 0x90, 0x01, 0x00, 0x00);
// add rax, [rip+disp32]
push(0x48, 0x03, 0x05, ...rel(CAVE + b.length + 4, 0x983c0d0));
// add rax, 18h
push(0x48, 0x83, 0xc0, 0x18);
// mov rcx, rax
push(0x48, 0x89, 0xc1);
// call 1DA5980h
push(0xe8, ...rel(CAVE + b.length + 4, 0x1da5980));
// add rsp, 20h
push(0x48, 0x83, 0xc4, 0x20);
// mov edi, [rsi+4h]
push(0x8b, 0x7e, 0x04);
// test edi, edi
push(0x85, 0xff);
// jmp 1DA585Bh
push(0xe9, ...rel(CAVE + b.length + 4, BACK));

console.log('length', b.length);
for (let i = 0; i < b.length; i += 8) {
  console.log((CAVE + i).toString(16).padStart(6, '0') + '  ' +
    b.slice(i, i + 8).map((x) => x.toString(16).padStart(2, '0')).join(' '));
}
fs.writeFileSync(process.argv[2] || 'cave.bin', Buffer.from(b));
