// 找出在合成镜像里命中两次的 navmesh 二级 size 模式，看两次命中处分别是什么
const fs = require('fs');

// 复现 Rust 测试里的合成镜像
const PATTERNS = [
  "80 3D ?? ?? ?? ?? 01 75 27 48 8D 0D ?? ?? ?? ?? BA 90 BD 91 17",
  "F6 C1 01 75 43 B9 ?? ?? ?? ?? 31 D2 E8 ?? ?? ?? ?? 84 C0 B8 ?? ?? ?? ?? BA 6C FE B6 F2",
  "39 C7 76 49 48 89 F9 B2 57 E8 ?? ?? ?? ?? 89 C1 E8 ?? ?? ?? ??",
  "39 0D ?? ?? ?? ?? 73 48 89 CE 48 8B 0D ?? ?? ?? ?? 48 85 C9 75 40",
  "89 F0 B9 10 00 00 00 48 C7 05 ?? ?? ?? ?? 00 00 00 00 C7 05 ?? ?? ?? ?? 00 00 00 00 48 69 D0 90 01 00 00",
  "39 C3 76 45 48 89 D9 B2 57 E8 C9 E1 75 03 48 89 F1 89 C2",
  "39 11 73 3A 48 89 CF 48 8B 49 08 89 D6 48 85 C9 75 33 89 F0 B9 10 00 00 00 48 C7 47 08 00 00 00 00 C7 07 00 00 00 00 48 69 D0 10 09 00 00",
  "89 F0 B9 10 00 00 00 48 C7 47 08 00 00 00 00 C7 07 00 00 00 00 48 69 D0 10 09 00 00",
];

const image = Buffer.alloc(0x3000, 0xcc);
PATTERNS.forEach((p, i) => {
  const bytes = p.split(/\s+/).map((t) => (t === "??" ? 0 : parseInt(t, 16)));
  const at = 0x1010 + i * 0x100;
  Buffer.from(bytes).copy(image, at);
});

const target = PATTERNS[7].split(/\s+/).map((t) => (t === "??" ? 0 : parseInt(t, 16)));
for (let at = 0; at + target.length <= image.length; at++) {
  if (image.subarray(at, at + target.length).equals(Buffer.from(target))) {
    console.log(`命中 @ ${at} (0x${at.toString(16)})`);
    console.log(`  周围: ${image.subarray(Math.max(0, at - 8), at + target.length + 8).toString('hex').match(/../g).join(' ')}`);
  }
}

// 各个槽的首地址
console.log('\n各槽首地址:');
PATTERNS.forEach((p, i) => {
  const at = 0x1010 + i * 0x100;
  const len = p.split(/\s+/).length;
  console.log(`  [${i}] @ 0x${at.toString(16)} (${at}) len=${len} -> 到 0x${(at + len).toString(16)}`);
});
