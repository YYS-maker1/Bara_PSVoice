// _skipcount.js — 用真实页面数据对比"断档"判定的几种口径各标多少行。
// 用法：node _analysis/re/_skipcount.js [章]
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..', '..');
const ch = process.argv[2] || '0102';
const html = fs.readFileSync(path.join(ROOT, '_analysis', 'quiz6', ch + '.html'), 'utf8');
const D = JSON.parse(html.match(/const DATA = (\{[\s\S]*?\});\r?\n/)[1]);

const ans = {};
for (const k in D.pre) ans[k] = String(D.pre[k][0]);

function run(mode) {
  const out = new Set();
  let prev = null;
  for (const p of D.pc) {
    if (p.kind === 'nar') continue;
    const v = ans[p.no];
    if (v !== undefined && v !== '') {
      const m = String(v).match(/^([A-Z]?)([0-9]+)$/);
      if (!m) { prev = null; continue; }
      const num = parseInt(m[2], 10);
      if (prev !== null) {
        const step = num - prev;
        if (mode === 'strict' && step !== 1) out.add(p.no);
        if (mode === 'fwd' && step > 1 && step <= 20) out.add(p.no);
        if (mode === 'any20' && step !== 1 && Math.abs(step) <= 20) out.add(p.no);
      }
      prev = num;
    }
  }
  return out;
}

const filled = Object.keys(ans).length;
for (const mode of ['fwd', 'any20', 'strict']) {
  const s = run(mode);
  console.log('%-7s 标 %3d 条（预填 %d，%.1f%%）', mode, s.size, filled, 100 * s.size / Math.max(1, filled));
}
const strict = run('strict'), fwd = run('fwd');
const extra = [...strict].filter(n => !fwd.has(n));
console.log('\n严格口径多出来的 %d 条（前 12）：', extra.length);
let i = 0;
for (const n of extra.sort((a, b) => a - b)) {
  if (i++ >= 12) break;
  // 找上一个填过的号
  let prev = null;
  for (let k = 0; k < n; k++) {
    const q = D.pc[k];
    if (q.kind === 'nar') continue;
    const v = ans[q.no];
    if (v !== undefined && v !== '') prev = v;
  }
  console.log('  行%-5d 上一个=%-6s 本行=%-6s %s', n + 1, prev, ans[n], D.pc[n].text.slice(0, 26).replace(/\n/g, ''));
}
