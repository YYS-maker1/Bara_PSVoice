r"""make_quiz.py — 把 offline_review.tsv 生成可点选的 HTML 问卷。

产出: _analysis\待确认问卷.html
用法: 双击打开 → 每句点一个候选（或"跳过") → 点"下载结果" → 把 tsfile 给我
"""
import sys, os, html, json

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = r"D:\Cyc Rose\Bara_re\_analysis"
SRC = os.path.join(A, "offline_review.tsv")
OUT = os.path.join(A, "待确认问卷.html")

rows = []
for line in open(SRC, encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 5 or p[0] == "chapter":
        continue
    ch, sim, pc = p[0], float(p[1]), p[2]
    cands = []
    for j in (3, 5, 7):
        if j + 1 < len(p) and p[j]:
            cands.append({"id": p[j], "text": p[j + 1]})
    if not cands:
        continue
    rows.append({"ch": ch, "sim": sim, "pc": pc, "cands": cands})

data = json.dumps(rows, ensure_ascii=False)

tpl = r"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<title>薔薇ノ木 语音配对确认</title>
<style>
 body{font-family:"Segoe UI","Microsoft YaHei",sans-serif;margin:16px;background:#1e1f22;color:#ddd}
 h1{font-size:18px;margin:0 0 6px}
 .bar{position:sticky;top:0;background:#1e1f22;padding:8px 0;border-bottom:1px solid #444;z-index:5}
 .q{border:1px solid #3a3b3f;border-radius:8px;margin:10px 0;padding:10px 12px;background:#26272b}
 .pc{font-size:15px;line-height:1.5;color:#fff;margin-bottom:6px}
 .meta{color:#888;font-size:12px;margin-bottom:6px}
 label.o{display:block;padding:4px 6px;border-radius:6px;cursor:pointer;font-size:13px;color:#cfcfcf}
 label.o:hover{background:#313236}
 label.o input{margin-right:6px}
 .sim{color:#7fb3ff;font-weight:600}
 .id{color:#9ad19a;font-family:Consolas,monospace}
 .skip{color:#c88}
 textarea{width:100%;height:120px;background:#17181a;color:#9ad19a;border:1px solid #3a3b3f;border-radius:6px;font-family:Consolas,monospace;font-size:12px}
 button{background:#3a6df0;color:#fff;border:0;border-radius:6px;padding:7px 14px;margin-right:8px;cursor:pointer;font-size:13px}
 button.g{background:#444}
 #cnt{color:#7fb3ff;font-weight:600}
</style></head><body>
<h1>薔薇ノ木 復刻版 · 语音配对确认</h1>
<div class="meta">共 <span id="total"></span> 句。每句选一个候选（或"跳过/没有对应"）。选择会自动保存在本机浏览器里，可随时关掉再来。</div>
<div class="meta">选完后点「下载结果」，把下载到的 <code>choices.tsv</code> 给我即可。</div>
<div class="bar">
  <label><input type="checkbox" id="onlyHigh" checked> 只看相似度 ≥ 0.90</label>
  <label style="margin-left:16px"><input type="checkbox" id="onlyMid"> 只看 0.80–0.90</label>
  <span style="margin-left:16px">已选 <span id="cnt">0</span> 句</span>
  <div style="margin-top:8px">
    <button onclick="dl()">下载结果</button>
    <button class="g" onclick="cp()">复制结果</button>
    <button class="g" onclick="clr()">清空选择</button>
  </div>
</div>
<div id="list"></div>
<h3>结果预览（下载的就是这个）</h3>
<textarea id="out" readonly></textarea>
<script>
const DATA = __DATA__;
const KEY = "bara_voice_choices_v1";
let choices = JSON.parse(localStorage.getItem(KEY) || "{}");

function render() {
  const onlyHigh = document.getElementById("onlyHigh").checked;
  const onlyMid = document.getElementById("onlyMid").checked;
  const list = document.getElementById("list");
  list.innerHTML = "";
  let shown = 0;
  DATA.forEach((r, i) => {
    if (onlyHigh && r.sim < 0.90) return;
    if (onlyMid && (r.sim < 0.80 || r.sim >= 0.90)) return;
    shown++;
    const d = document.createElement("div");
    d.className = "q";
    let opts = "";
    r.cands.forEach((c, k) => {
      const val = c.id;
      const checked = choices[i] === val ? "checked" : "";
      opts += `<label class="o"><input type="radio" name="q${i}" value="${val}" ${checked}
        onchange="pick(${i},'${val}')"><span class="id">${c.id}</span> ${esc(c.text)}
        </label>`;
    });
    opts += `<label class="o skip"><input type="radio" name="q${i}" value="-" ${choices[i] === "-" ? "checked" : ""}
      onchange="pick(${i},'-')">跳过 / 没有对应录音</label>`;
    d.innerHTML = `<div class="meta">${r.ch} 章 · 相似度 <span class="sim">${r.sim.toFixed(2)}</span></div>
      <div class="pc">${esc(r.pc)}</div>${opts}`;
    list.appendChild(d);
  });
  document.getElementById("total").textContent = shown;
  update();
}
function esc(s){return (s||"").replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}
function pick(i, v) {
  choices[i] = v;
  localStorage.setItem(KEY, JSON.stringify(choices));
  update();
}
function update() {
  const lines = ["chapter\tpc_text\tpick"];
  let n = 0;
  DATA.forEach((r, i) => {
    if (choices[i]) { lines.push(`${r.ch}\t${r.pc}\t${choices[i]}`); n++; }
  });
  document.getElementById("out").value = lines.join("\n");
  document.getElementById("cnt").textContent = n;
}
function dl() {
  const blob = new Blob([document.getElementById("out").value], {type:"text/plain;charset=utf-8"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "choices.tsv";
  a.click();
}
function cp() {
  const t = document.getElementById("out");
  t.select(); document.execCommand("copy");
  alert("已复制，粘贴给我也行");
}
function clr() {
  if (!confirm("清空所有选择？")) return;
  choices = {}; localStorage.setItem(KEY, "{}"); render();
}
document.getElementById("onlyHigh").onchange = render;
document.getElementById("onlyMid").onchange = render;
render();
</script></body></html>"""

open(OUT, "w", encoding="utf-8").write(tpl.replace("__DATA__", data))
print("写出 %s（%d 句）" % (OUT, len(rows)))
print("  相似度 >=0.90: %d 条 / 0.80-0.90: %d 条 / 全部: %d 条"
      % (sum(1 for r in rows if r["sim"] >= 0.9),
         sum(1 for r in rows if 0.8 <= r["sim"] < 0.9), len(rows)))
