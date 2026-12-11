// _skiptest.js — 离线测 quiz_full.py 模板里 skipRows() 的判定（不依赖浏览器）。
// 用法：node _analysis/re/_skiptest.js
const fs = require('fs');
const path = require('path');

const py = fs.readFileSync(path.join(__dirname, '..', '..', '_analysis', 'quiz_full.py'), 'utf8');
const m = py.match(/function skipRows\([\s\S]*?\r?\n\}\r?\n/);
if (!m) { console.error('没找到 skipRows'); process.exit(1); }
eval(m[0]);

function row(no, kind, state, nvid) {
  return { no: no, kind: kind, state: state || 'todo', nvid: nvid || '', mapped: kind !== 'nar' && state !== 'native' };
}

const ps = [
  { rec: 1, vid: 'ka000001', n: 1 },
  { rec: 2, vid: 'mi000002', n: 2 },
  { rec: 3, vid: 'ka000003', n: 3 },
  { rec: 4, vid: 'mi000004', n: 4 },
  { rec: 5, vid: 'ka000005', n: 5 },
  { rec: 6, vid: 'mi000006', n: 6 },
];
const pc = [
  row(0, 'line', 'todo'),           // 填 1
  row(1, 'line', 'native', 'mi000002'), // 原生，占 2
  row(2, 'line', 'todo'),           // 填 3 → 和 2 连续，不该高亮
  row(3, 'line', 'todo'),           // 填 5 → 跳过 4 → 高亮
  row(4, 'line', 'todo'),           // 空 → 不参与，也不打断
  row(5, 'line', 'todo'),           // 填 6 → 上一个算过的是 5 → 连续，不高亮
];
const scenes = [{ tag: '' }];
const pcDiv = { 0: 0 };

const ans1 = { 0: '1', 2: '3', 3: '5', 5: '6' };
const bad1 = skipRows(pc, ans1, pcDiv, scenes, ps);
console.log('用例1 →', [...bad1], '（期望 [3]）');

const ans2 = { 0: '1', 2: '4', 5: '6' };
const bad2 = skipRows(pc, ans2, pcDiv, scenes, ps);
console.log('用例2 →', [...bad2], '（期望 [2,5]：4 之后直接跳 6，5 被跳过）');

const ans3 = {};
const bad3 = skipRows(pc, ans3, pcDiv, scenes, ps);
console.log('用例3（全空）→', [...bad3], '（期望 []）');

// 倒退也算"非连续"（用户实测 0102：1462 → 1392 这种脚本切换重新起号，要标）
const pc2 = [row(0, 'line'), row(1, 'line'), row(2, 'line')];
const pcDiv2 = { 0: 0, 2: 1 };
const scenes2 = [{ tag: 'A' }, { tag: 'B' }];
const bad4 = skipRows(pc2, { 0: '1344', 1: '1346', 2: '1347' }, pcDiv2, scenes2, ps);
console.log('用例4（跨场景 + 漏号）→', [...bad4], '（期望 [1]）');

const bad5 = skipRows(pc2, { 0: '1462', 1: '1392', 2: '1393' }, pcDiv2, scenes2, ps);
console.log('用例5（倒退）→', [...bad5], '（期望 [1]）');

// 显式带场景字母、且字母不同 → 不比较
const bad6 = skipRows(pc2, { 0: 'A5', 1: 'B9', 2: 'B10' }, pcDiv2, scenes2, ps);
console.log('用例6（不同场景字母）→', [...bad6], '（期望 []）');
