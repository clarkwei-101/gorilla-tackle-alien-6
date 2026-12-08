// 把一段代码包装成最小 PE, 让 dumpbin /DISASM 能反汇编
// 用法: node make-pe.js <exe> <startRva> <length> <out.exe>
const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);
const startRva = parseInt(process.argv[3], 16);
const len = parseInt(process.argv[4], 16);
const out = process.argv[5];

const pe = b.readUInt32LE(0x3c);
const n = b.readUInt16LE(pe + 6);
const os = b.readUInt16LE(pe + 0x14);
const ss = pe + 0x18 + os;
let off = -1;
for (let i = 0; i < n; i++) {
  const o = ss + i * 40;
  const va = b.readUInt32LE(o + 12), vs = b.readUInt32LE(o + 8);
  const rs = b.readUInt32LE(o + 16), ro = b.readUInt32LE(o + 20);
  if (startRva >= va && startRva < va + Math.max(vs, rs)) { off = ro + (startRva - va); break; }
}
if (off < 0) { console.error('RVA 不在文件内'); process.exit(1); }
const code = b.subarray(off, off + len);

const FILE_ALIGN = 0x200;
const SECT_ALIGN = 0x1000;
const imageBase = 0x140000000n;
const codeRva = 0x1000;
const headersSize = 0x400;
const codeRawOff = headersSize;
const codeRawSize = Math.ceil(code.length / FILE_ALIGN) * FILE_ALIGN;
const imageSize = codeRva + Math.ceil(code.length / SECT_ALIGN) * SECT_ALIGN;

const buf = Buffer.alloc(codeRawOff + codeRawSize);
buf.writeUInt16LE(0x5a4d, 0);                       // MZ
buf.writeUInt32LE(0x80, 0x3c);                     // e_lfanew
const peOff = 0x80;
buf.writeUInt32LE(0x00004550, peOff);              // "PE\0\0"
buf.writeUInt16LE(0x8664, peOff + 4);              // machine x64
buf.writeUInt16LE(1, peOff + 6);                   // 1 section
buf.writeUInt16LE(0xf0, peOff + 0x14);             // size of optional header
buf.writeUInt16LE(0x2022, peOff + 0x16);           // characteristics: EXECUTABLE | LARGE_ADDRESS_AWARE | DLL? -> 0x2022 = EXEC|LA
buf.writeUInt16LE(0x20b, peOff + 0x18);            // magic PE32+
buf.writeUInt32LE(codeRawSize, peOff + 0x18 + 16); // size of code
buf.writeUInt32LE(0, peOff + 0x18 + 20);
buf.writeUInt32LE(0, peOff + 0x18 + 24);
buf.writeUInt16LE(0x1000, peOff + 0x18 + 28);      // entry point RVA
buf.writeUInt32LE(codeRva, peOff + 0x18 + 32);     // base of code
buf.writeBigUInt64LE(imageBase, peOff + 0x18 + 24); // image base
buf.writeUInt32LE(0x1000, peOff + 0x18 + 56);      // section alignment
buf.writeUInt32LE(FILE_ALIGN, peOff + 0x18 + 60);  // file alignment
buf.writeUInt16LE(6, peOff + 0x18 + 68);           // OS ver
buf.writeUInt16LE(0, peOff + 0x18 + 70);
buf.writeUInt32LE(6, peOff + 0x18 + 72);
buf.writeUInt32LE(0, peOff + 0x18 + 76);
buf.writeUInt16LE(6, peOff + 0x18 + 80);
buf.writeUInt16LE(0, peOff + 0x18 + 82);
buf.writeUInt32LE(0, peOff + 0x18 + 84);
buf.writeUInt32LE(imageSize, peOff + 0x18 + 88);   // size of image
buf.writeUInt32LE(headersSize, peOff + 0x18 + 92); // size of headers
buf.writeUInt32LE(0, peOff + 0x18 + 96);           // checksum
buf.writeUInt16LE(3, peOff + 0x18 + 100);          // subsystem: console
buf.writeUInt32LE(0x100000, peOff + 0x18 + 108);   // stack reserve
buf.writeUInt32LE(0x1000, peOff + 0x18 + 112);
buf.writeUInt32LE(0x100000, peOff + 0x18 + 116);   // heap reserve
buf.writeUInt32LE(0x1000, peOff + 0x18 + 120);
buf.writeUInt32LE(16, peOff + 0x18 + 128);         // number of data dirs
// section table
const sec = peOff + 0x18 + 0xf0;
buf.write('.t\0\0\0\0\0', sec, 'ascii');
buf.writeUInt32LE(code.length, sec + 8);          // virtual size
buf.writeUInt32LE(codeRva, sec + 12);             // virtual address
buf.writeUInt32LE(codeRawSize, sec + 16);         // size of raw data
buf.writeUInt32LE(codeRawOff, sec + 20);          // pointer to raw data
buf.writeUInt32LE(0x60000020, sec + 36);          // characteristics: CODE | EXECUTE | READ

code.copy(buf, codeRawOff);
fs.writeFileSync(out, buf);
console.log(`已写出 ${out}  段起始 RVA 0x${codeRva.toString(16).toUpperCase()} (对应原 0x${startRva.toString(16).toUpperCase()})`);
