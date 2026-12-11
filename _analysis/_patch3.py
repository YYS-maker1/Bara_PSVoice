p=r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.py"
s=open(p,encoding="utf-8").read()
reps = [
 # 1) 左右独立滚动 + 已选高亮样式
 (" .cols{display:grid;grid-template-columns:1fr 1fr;gap:14px}\n",
  " .cols{display:grid;grid-template-columns:1fr 1fr;gap:14px}\n"
  " .col{max-height:calc(100vh - 180px);overflow:auto;border:1px solid #e6e8ec;border-radius:6px}\n"
  " tr.used td{background:#dbeafe}\n"
  " tr.used td.psnum{color:#1d4ed8;font-weight:800}\n"),
 # 2) 表头在各自滚动容器里吸顶
 (" th{background:#f0f2f5;position:sticky;top:56px}",
  " th{background:#f0f2f5;position:sticky;top:0;z-index:1}"),
 # 3) 左侧行加 id，便于高亮
 ('`<tr><td class="psnum">${i+1}</td><td>${s.title}</td>',
  '`<tr id="ps-${pi}-${i}"><td class="psnum">${i+1}</td><td>${s.title}</td>'),
 # 4) 两栏各自成为 .col
 ('<div class="cols">\n        <div><table><thead><tr><th>PS#</th>',
  '<div class="cols">\n        <div class="col"><table><thead><tr><th>PS#</th>'),
 ('<div><table><thead><tr><th>PC#</th>',
  '<div class="col"><table><thead><tr><th>PC#</th>'),
 # 5) markUnclaimed 改成真正的高亮
 ("""function markUnclaimed(){
  const pg = PAGES[cur];
  const used = new Set();
  pg.pc.forEach((_, i) => { const v = ans[pg.pair + "|" + i]; if (v) used.add(String(v)); });
  document.querySelectorAll(".page.on tbody tr").forEach(() => {});
}""",
  """function markUnclaimed(){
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
}"""),
 # 6) 换页时也刷新高亮
 ("""function nav(d){
  cur = Math.max(0, Math.min(PAGES.length - 1, cur + d));
  document.querySelectorAll(".page").forEach((e, i) => e.classList.toggle("on", i === cur));
  document.getElementById("pg").textContent = `第 ${cur+1} / ${PAGES.length} 页`;
}""",
  """function nav(d){
  cur = Math.max(0, Math.min(PAGES.length - 1, cur + d));
  document.querySelectorAll(".page").forEach((e, i) => e.classList.toggle("on", i === cur));
  document.getElementById("pg").textContent = `第 ${cur+1} / ${PAGES.length} 页`;
  markUnclaimed();
}"""),
]
for old,new in reps:
    if old not in s:
        print("!! 未找到:", old[:60]); continue
    s=s.replace(old,new,1)
open(p,"w",encoding="utf-8",newline="\n").write(s)
print("patched")
