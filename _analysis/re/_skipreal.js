// _skipreal.js — 拿真实 quiz6 页面里的 DATA 跑一遍 skipRows，看预填答案会不会被大面积标黄/标蓝。
// 用法：node _analysis/re/_skipreal.js [章] [最多打印几行]
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..', '..');
const ch = process.argv[2] || '0106';
const show = parseInt(process.argv[3] || '8', 10);

const html = fs.readFileSync(path.join(ROOT, '_analysis', 'quiz6', ch + '.html'), 'utf8');
const m = html.match(/const DATA = (\{[\s\S]*?\});\r?\n/);
if (!m) { console.error('没找到 DATA'); process.exit(1); }
const DATA = JSON.parse(m[1]);

const py = fs.readFileSync(path.join(ROOT, '_analysis', 'quiz_full.py'), 'utf8');
const fm = py.match(/function skipRows\([\s\S]*?\r?\n\}\r?\n/);
eval(fm[0]);

const PC_DIV = {};
DATA.scenes.forEach((s, i) => { PC_DIV[s.pc_at] = i; });

// 用"预填"当答案，模拟刚打开页面的状态
const ans = {};
for (const k in (DATA.pre || {})) ans[k] = String(DATA.pre[k][0]);

const bad = skipRows(DATA.pc, ans, PC_DIV, DATA.scenes, DATA.ps);
const filled = Object.keys(ans).length;
const pct = (100 * bad.size / Math.max(1, filled)).toFixed(1);
console.log('%s：预填 %d 条，被标"断档"的 %d 条（%s%%）', ch, filled, bad.size, pct);

// 可选：查某一行（1 起）有没有被标
const probe = parseInt(process.argv[4] || '0', 10);
if (probe > 0) {
  const no = probe - 1;
  const p = DATA.pc[no];
  console.log('  行%d：答案=%s 被标=%s  %s', probe, ans[no] === undefined ? '(空)' : ans[no], bad.has(no), p.text.slice(0, 34).replace(/\n/g, ''));
}
let n = 0;
for (const no of [...bad].sort((a, b) => a - b)) {
  if (n++ >= show) break;
  const p = DATA.pc[no];
  // 找上一个填过的号、以及中间隔了几条台词行
  let prev = null, between = 0;
  for (let i = 0; i < no; i++) {
    const q = DATA.pc[i];
    if (q.kind === 'nar') continue;
    const v = ans[q.no];
    if (v !== undefined && v !== '') { prev = parseInt(String(v).replace(/^[A-Z]/, ''), 10); between = 0; }
    else between++;
  }
  console.log('  行%-5d 答案=%-6s 上一个=%-6s 中间隔 %d 条 │ %s',
    no + 1, ans[no], prev, between, p.text.slice(0, 30).replace(/\n/g, ''));
}
