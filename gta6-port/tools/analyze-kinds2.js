// 详细分析 console pipeline 描述
const s = process.argv[2];
const words = s.split(',').map(x => BigInt('0x' + x.trim().replace(/^0x/, '')));
const hex = v => '0x' + v.toString(16).padStart(16, '0');
console.log('=== 头部 9 个字 ===');
for (let i = 0; i < 9 && i < words.length; i++) console.log(`  [${i}] ${hex(words[i])}`);
console.log('\n=== 组 (从索引 9 起, 每组 6 个字: type/index/value + ptr/ptr/0xe) ===');
for (let i = 9; i + 5 < words.length; i += 6) {
  const idx = words[i+1];
  console.log(`  index=${idx}  type=${hex(words[i])}  value=${hex(words[i+2])}  ptr1=${hex(words[i+3])} ptr2=${hex(words[i+4])} tag=${words[i+5]}`);
}
