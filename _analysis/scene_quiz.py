"""scene_quiz.py — 生成「PS 场景 ↔ PC 场景」连线问卷（单文件 HTML）。

数据源：
  PC : nya\\scenevoice.xtx                      （游戏目录里的活动写真表）
  PS2: _analysis\\scenevoice_ps2.txt             （从 AFS01 entry 939 抽出）
  PSP: _analysis\\scenevoice_psp.txt             （从 afs01 entry 954 抽出）

活动写真表格式：`[人物＆配对]` 分段，每条 `@sc<场景标识> <语音ID|!占位> <标题> <备注…>`

输出 `_analysis\\scene_quiz.html`：每页一个人物配对，左栏 PS 场景（编号 1..n），
右栏 PC 场景（每行填"对应 PS 的几号"，PC 独有填 0），可导出 TSV。
"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
OUT = os.path.join(A, "scene_quiz.html")


def parse(path, enc="cp932"):
    secs = collections.OrderedDict()
    sec = None
    with open(path, encoding=enc, errors="replace") as f:
        for l in f:
            s = l.strip()
            if not s:
                continue
            if s.startswith("[") and s.endswith("]"):
                sec = s[1:-1]
                secs.setdefault(sec, [])
                continue
            if s.startswith("@sc") and sec is not None:
                p = s[3:].split()
                sid = p[0] if p else ""
                vid = p[1] if len(p) > 1 else ""
                title = " ".join(p[2:]) if len(p) > 2 else ""
                secs[sec].append({"id": sid, "vid": vid, "title": title})
    # 同一配对在表里会出现两遍（日×金 / 金×日 内容相同），按"标识+语音ID+标题"去重
    for k, rows in secs.items():
        seen, keep = set(), []
        for r in rows:
            key = (r["id"], r["vid"], r["title"])
            if key in seen:
                continue
            seen.add(key)
            keep.append(r)
        secs[k] = keep
    return secs


def main():
    pc = parse(os.path.join(ROOT, "nya", "scenevoice.xtx"))
    ps2 = parse(os.path.join(A, "scenevoice_ps2.txt"), "utf-8")
    psp = parse(os.path.join(A, "scenevoice_psp.txt"), "utf-8")
    print("PC  %d 组 / %d 条" % (len(pc), sum(len(v) for v in pc.values())))
    print("PS2 %d 组 / %d 条" % (len(ps2), sum(len(v) for v in ps2.values())))
    print("PSP %d 组 / %d 条" % (len(psp), sum(len(v) for v in psp.values())))

    pairs = list(pc.keys())
    for k in ps2:
        if k not in pairs:
            pairs.append(k)

    # PS 里单列的组，PC 合并到了别的组里（用户确认：要×誠司 在 PC 里并入 要×幹彦）
    MERGE = {"要＆誠司": "要＆幹彦"}
    into = collections.defaultdict(list)
    for src, dst in MERGE.items():
        into[dst].append(src)

    pages = []
    for k in pairs:
        if k in MERGE:
            continue
        ps = list(ps2.get(k, []))
        pspx = list(psp.get(k, []))
        for src in into.get(k, []):
            for x in ps2.get(src, []):
                ps.append({"id": x["id"], "vid": x["vid"],
                           "title": "［%s］%s" % (src, x["title"])})
            for x in psp.get(src, []):
                pspx.append({"id": x["id"], "vid": x["vid"],
                             "title": "［%s］%s" % (src, x["title"])})
        pages.append({
            "pair": k,
            "ps": ps,
            "psp": pspx,
            "pc": pc.get(k, []),
            "note": ("PS 侧已并入 " + "、".join(into[k])) if into.get(k) else "",
        })

    # 付録里的"月村手記"：活动写真之外的单篇，PS/PC 各一份，单独一页确认
    pages.append({
        "pair": "月村手記（付録）",
        "ps": [{"id": "月村手記", "vid": "", "title": "月村手記（PS 版・有配音）"}],
        "psp": [{"id": "月村手記", "vid": "", "title": "月村手記（PSP 版・有配音）"}],
        "pc": [{"id": "月村手記", "vid": "", "title": "月村手記（PC 版）"}],
        "note": "付録单篇：确认 PS/PC 是同一篇即可（填 1 或留空）",
    })

    data = json.dumps(pages, ensure_ascii=False)
    html = """<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>场景连线问卷</title>
<style>
 body{font:14px/1.6 system-ui,"Microsoft YaHei",sans-serif;margin:0;background:#f5f6f8;color:#222}
 header{position:sticky;top:0;background:#fff;border-bottom:1px solid #ddd;padding:10px 16px;z-index:9}
 h1{font-size:16px;margin:0 0 6px}
 .bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
 button{padding:6px 12px;border:1px solid #999;background:#fff;border-radius:6px;cursor:pointer}
 button.primary{background:#2563eb;color:#fff;border-color:#2563eb}
 main{padding:16px;max-width:1200px;margin:0 auto}
 .page{display:none;background:#fff;border:1px solid #ddd;border-radius:8px;padding:14px;margin-bottom:14px}
 .page.on{display:block}
 .cols{display:grid;grid-template-columns:1fr 1fr;gap:14px}
 .col{max-height:calc(100vh - 180px);overflow:auto;border:1px solid #e6e8ec;border-radius:6px}
 tr.used td{background:#dbeafe}
 tr.used td.psnum{color:#1d4ed8;font-weight:800}
 table{width:100%;border-collapse:collapse;font-size:13px}
 th,td{border:1px solid #e2e5ea;padding:4px 6px;text-align:left;vertical-align:top}
 th{background:#f0f2f5;position:sticky;top:0;z-index:1}
 .psnum{font-weight:700;color:#2563eb}
 input{width:64px;padding:3px;border:1px solid #bbb;border-radius:4px}
 .done{background:#e8f7ee}
 .ps-only{color:#b45309}
 small{color:#666}
</style></head><body>
<header>
 <h1>活动写真场景连线 — PS 场景 ↔ PC 场景</h1>
 <div class="bar">
  <button onclick="nav(-1)">← 上一页</button>
  <span id="pg"></span>
  <button onclick="nav(1)">下一页 →</button>
  <button class="primary" onclick="exportTSV()">导出结果 TSV</button>
  <button onclick="clearAll()">清空</button>
  <small>右栏每行填「PS 的编号」；PC 独有填 0；PS 独有就在左栏标了 <span class="ps-only">✗ 未认领</span></small>
 </div>
</header>
<main id="main"></main>
<script>
const PAGES = __DATA__;
let cur = 0;
const KEY = "scene_quiz_v1";
let ans = JSON.parse(localStorage.getItem(KEY) || "{}");

function render(){
  const m = document.getElementById("main");
  m.innerHTML = "";
  PAGES.forEach((pg, pi) => {
    const d = document.createElement("div");
    d.className = "page" + (pi === cur ? " on" : "");
    const psRows = pg.ps.map((s, i) =>
      `<tr id="ps-${pi}-${i}"><td class="psnum">${i+1}</td><td>${s.title}</td><td><small>${s.id}</small></td>
       <td><small>${s.vid}</small></td></tr>`).join("");
    const psCount = pg.ps.length;
    const pcRows = pg.pc.map((s, i) => {
      const k = pg.pair + "|" + i;
      const v = ans[k] === undefined ? "" : ans[k];
      return `<tr id="row-${pi}-${i}"><td>${i+1}</td><td>${s.title}</td>
        <td><small>${s.id}</small></td><td><small>${s.vid}</small></td>
        <td><input type="number" min="0" max="${psCount}" value="${v}"
             oninput="setAns('${pg.pair}',${i},this.value,${pi})"></td></tr>`;
    }).join("");
    d.innerHTML = `<h2 style="font-size:15px;margin:0 0 10px">${pg.pair}
      <small>PS ${pg.ps.length} 条 / PC ${pg.pc.length} 条${pg.note ? "　—　" + pg.note : ""}</small></h2>
      <div class="cols">
        <div class="col"><table><thead><tr><th>PS#</th><th>标题（PS 活动写真）</th><th>场景标识</th><th>语音ID</th></tr></thead>
        <tbody>${psRows || "<tr><td colspan=4><small>（PS 侧没有这一组）</small></td></tr>"}</tbody></table></div>
        <div class="col"><table><thead><tr><th>PC#</th><th>标题（PC 活动写真）</th><th>场景标识</th><th>语音ID</th><th>对应 PS#</th></tr></thead>
        <tbody>${pcRows}</tbody></table></div>
      </div>`;
    m.appendChild(d);
  });
  document.getElementById("pg").textContent = `第 ${cur+1} / ${PAGES.length} 页`;
  markUnclaimed();
}
function setAns(pair, i, val, pi){
  ans[pair + "|" + i] = val;
  localStorage.setItem(KEY, JSON.stringify(ans));
  const row = document.getElementById("row-" + pi + "-" + i);
  if (row) row.className = val === "" ? "" : "done";
  markUnclaimed();
}
function markUnclaimed(){
  // 左栏高亮：已经被某个 PC 行填过的 PS 编号，对应行变蓝
  const pg = PAGES[cur];
  const used = new Set();
  pg.pc.forEach((_, i) => {
    const v = String(ans[pg.pair + "|" + i] ?? "").trim();
    if (v !== "") used.add(parseInt(v, 10));
  });
  pg.ps.forEach((_, i) => {
    const tr = document.getElementById("ps-" + cur + "-" + i);
    if (tr) tr.classList.toggle("used", used.has(i + 1));
  });
}
function nav(d){
  cur = Math.max(0, Math.min(PAGES.length - 1, cur + d));
  document.querySelectorAll(".page").forEach((e, i) => e.classList.toggle("on", i === cur));
  document.getElementById("pg").textContent = `第 ${cur+1} / ${PAGES.length} 页`;
  markUnclaimed();
}
function clearAll(){ if(confirm("清空所有填写？")){ ans = {}; localStorage.removeItem(KEY); render(); } }
function exportTSV(){
  let out = ["pair\\tpc_index\\tpc_title\\tpc_id\\tps_index\\tps_title"];
  PAGES.forEach(pg => {
    pg.pc.forEach((s, i) => {
      const v = ans[pg.pair + "|" + i] || "";
      const ps = v ? pg.ps[parseInt(v,10)-1] || {} : {};
      out.push([pg.pair, i+1, s.title, s.id, v, ps.title || ""].join("\\t"));
    });
  });
  const blob = new Blob([out.join("\\n")], {type:"text/tab-separated-values;charset=utf-8"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "scene_match.tsv";
  a.click();
}
render();
</script></body></html>"""
    html = html.replace("__DATA__", data)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print("写出 %s（%.0f KB，%d 页）" % (OUT, len(html) / 1024, len(pages)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
