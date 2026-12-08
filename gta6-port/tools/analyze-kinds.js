// 分析 console pipeline 描述的 kinds 数组
// 用法: node analyze-kinds.js "<kinds 十六进制>"
const s = process.argv[2];
const words = s.split(',').map(x => BigInt('0x' + x.trim().replace(/^0x/, '')));
console.log(`共 ${words.length} 个字\n`);
// 按 3 个一组看 (pointer, size, kind) 或其他组合
for (let i = 0; i + 2 < words.length; i += 3) {
  const a = words[i], b = words[i+1], c = words[i+2];
  const hex = v => '0x' + v.toString(16);
  console.log(`[${String(i).padStart(3)}] ${hex(a).padEnd(16)} ${hex(b).padEnd(16)} ${hex(c).padEnd(16)}   b=${b} c=${c}`);
}
