// _skiphilite.js — 用最小 DOM 打桩把问答页的 JS 跑起来，检查
//   ① render() 有没有抛异常  ② maprow / nativo / skipnum 类的数量
//   ③ 聚焦输入框时那一行会不会拿到 pcsel（柠檬黄）  ④ 改值时水蓝会不会跟着变
// 用法：node _analysis/re/_skiphilite.js [章] [聚焦行号] [改值行号]
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..', '..');
const ch = process.argv[2] || '0102';
const focusRow = parseInt(process.argv[3] || '158', 10);
const editRow = parseInt(process.argv[4] || '342', 10);
const pickRow = parseInt(process.argv[5] || '0', 10);   // 顺便打印这一行的答案（查自动补齐）
const html = fs.readFileSync(path.join(ROOT, '_analysis', 'quiz6', ch + '.html'), 'utf8');
const script = html.match(/<script>([\s\S]*)<\/script>/)[1];

function mkEl(id) {
  const cls = new Set();
  return {
    id, innerHTML: '', textContent: '', value: '', checked: false,
    dataset: {}, style: {}, className: '',
    classList: {
      add(...c) { c.forEach(x => cls.add(x)); },
      remove(...c) { c.forEach(x => cls.delete(x)); },
      contains(c) { return cls.has(c); },
      toggle(c, on) { on ? cls.add(c) : cls.delete(c); },
    },
    addEventListener() {}, focus() {}, select() {}, scrollIntoView() {},
    querySelectorAll() { return []; }, appendChild() {},
  };
}
const els = {}, store = {};

global.document = {
  getElementById(id) {
    if (!els[id]) els[id] = mkEl(id);
    return els[id];
  },
  querySelectorAll() { return []; },
  querySelector() { return null; },
  createElement(tag) { return mkEl(tag); },
  addEventListener() {},
  get activeElement() { return null; },
  body: mkEl('body'),
};
global.window = { addEventListener() {}, scrollTo() {}, scrollY: 0 };
global.localStorage = {
  _d: store,
  getItem(k) { return k in this._d ? this._d[k] : null; },
  setItem(k, v) { this._d[k] = String(v); },
};
global.setTimeout = () => 0;
global.alert = () => {};
global.confirm = () => false;
global.location = { hash: '', search: '', href: '', reload() {} };
global.navigator = { clipboard: null };

const probe = `
;(function(){
  const out = {};
  try {
    render();
    const h = document.getElementById('tb-pc').innerHTML;
    out.pcRows = (h.match(/id="pc-/g) || []).length;
    out.maprow = (h.match(/class="maprow"/g) || []).length;
    out.nativo = (h.match(/class="nativo"/g) || []).length;
    out.skipHTML = (h.match(/class="skipnum"/g) || []).length;
    let skip = 0;
    DATA.pc.forEach(p => {
      const e = document.getElementById('pc-' + p.no);
      if (e && e.classList.contains('skipnum')) skip++;
    });
    out.skip = skip;
    out.info = (document.getElementById('findinfo') || {}).textContent || '';
    // 聚焦 → 那一行应有 pcsel（柠檬黄）
    const n1 = ${focusRow} - 1;
    hlPS(String(ans[n1] || ''), n1);
    out.pcsel = document.getElementById('pc-' + n1).classList.contains('pcsel');
    // 改值 → 水蓝要跟着变
    const n2 = ${editRow} - 1;
    const e2 = document.getElementById('pc-' + n2);
    out.before = e2.classList.contains('skipnum');
    setv(n2, '1347');
    out.after = e2.classList.contains('skipnum');
    if (${pickRow} > 0) {
      const pr = ${pickRow} - 1;
      out.pickRow = ${pickRow};
      out.pickVal = ans[pr] === undefined ? '(空)' : String(ans[pr]);
      out.pickText = DATA.pc[pr] ? DATA.pc[pr].text.slice(0, 30).replace(/\\n/g, '') : '';
    }
    // 断档跳转：连点两次 ▼ 应该落到两个不同的行
    lastSkipNo = -1;
    jumpSkip(1); out.jump1 = (document.getElementById('findinfo') || {}).textContent;
    jumpSkip(1); out.jump2 = (document.getElementById('findinfo') || {}).textContent;
    jumpSkip(-1); out.jump3 = (document.getElementById('findinfo') || {}).textContent;
  } catch (e) {
    out.error = e.message;
    out.stack = (e.stack || '').split('\\n').slice(0, 4).join(' | ');
  }
  window.__probe = out;
})();
`;

eval(script + probe);
const r = global.window.__probe || {};
if (r.error) {
  console.log('%s 运行出错：%s', ch, r.error);
  console.log('  ' + (r.stack || ''));
  process.exit(1);
}
console.log('%s：PC 行 %d，maprow %d，nativo %d，skipnum(水蓝) %d，HTML 里直接带 skipnum %d',
  ch, r.pcRows, r.maprow, r.nativo, r.skip, r.skipHTML);
if (r.info) console.log('  页面提示：%s', r.info);
console.log('  hlPS(行%d) → pcsel=%s（期望 true）', focusRow, r.pcsel);
console.log('  setv(行%d→1347) 水蓝 %s → %s（期望变 false）', editRow, r.before, r.after);
if (r.pickRow) console.log('  行%d 的答案=%s  %s', r.pickRow, r.pickVal, r.pickText || '');
if (r.jump1) {
  console.log('  断档跳转：▼ %s  → ▼ %s  → ▲ %s', r.jump1, r.jump2, r.jump3);
}
process.exit(0);
