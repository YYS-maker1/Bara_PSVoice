# -*- coding: utf-8 -*-
"""_jumpcheck.py — 在真浏览器里验证「断档 ▲/▼」是按当前页面位置找的。

做法：拷一份 quiz6/<章>.html，塞一段自检脚本进去，用 headless Chrome --dump-dom 把结果打回 DOM。
自检脚本会：
  1. 记录页面里所有水蓝断档行（skipRows）；
  2. 从"滚到最上面"开始连点 ▼ 三次，记下每次跳到的行号；
  3. 手动把 PC 列滚到中间某个断档行附近，再点 ▼ / ▲，看是不是从那儿接着找；
  4. 把结果写进 <div id="jumpout">，dump 出来读。
用法：py _analysis\\re\\_jumpcheck.py [章]
"""
import io
import os
import re
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CHROME = r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
ch = sys.argv[1] if len(sys.argv) > 1 else "0102"

src = os.path.join(ROOT, "_analysis", "quiz6", ch + ".html")
html = io.open(src, encoding="utf-8").read()

TEST = r"""
<script>
window.addEventListener("load", function(){
  var out = [];
  function bads(){
    var a = Array.from(skipRows(DATA.pc, ans, PC_DIV, DATA.scenes, DATA.ps));
    a.sort(function(x, y){ return x - y; });
    return a;
  }
  var bad = bads();
  function info(){ var e = document.getElementById("findinfo"); return e ? e.textContent : "?"; }
  function col(){ return document.getElementById("pc-" + bad[0]).closest(".col"); }
  out.push("断档总数=" + bad.length);
  // 1) 滚回最上面，连点三次 ▼
  col().scrollTop = 0;
  var seq = [];
  for (var k = 0; k < 3; k++){
    jumpSkip(1);
    seq.push(info().replace(/^断档 /, "").replace(/（行.*/, ""));
  }
  out.push("从顶部连点▼:" + seq.join(" | "));
  // 2) 手动滚到第 2/3 处，再 ▼ / ▲
  var far = bad[Math.floor(bad.length * 2 / 3)];
  var el = document.getElementById("pc-" + far);
  col().scrollTop = el.offsetTop - col().clientHeight / 2;
  var before = bad.filter(function(n){
    var r = document.getElementById("pc-" + n).getBoundingClientRect();
    var b = col().getBoundingClientRect();
    return r.bottom < b.top + b.height / 2;
  });
  jumpSkip(1);
  out.push("滚到约第" + (bad.indexOf(far) + 1) + "个后点▼ → " + info().replace(/（行.*/, ""));
  jumpSkip(-1);
  out.push("紧接着点▲ → " + info().replace(/（行.*/, ""));
  jumpSkip(-1);
  out.push("再点▲ → " + info().replace(/（行.*/, ""));
  // 3) 边界：滚到最底点▼、滚到最顶点▲ —— 应该"原地不动"，不绕回另一端
  col().scrollTop = col().scrollHeight;
  jumpSkip(1);
  out.push("滚到最底再点▼ → " + info());
  col().scrollTop = 0;
  jumpSkip(-1);
  out.push("滚到最顶再点▲ → " + info());
  var d = document.createElement("div");
  d.id = "jumpout";
  d.textContent = "JUMPSKIP||" + out.join(" ;; ") + "||END";
  document.body.appendChild(d);
});
</script>
"""
out_html = html.replace("</body>", TEST + "</body>")
tmp = os.path.join(tempfile.gettempdir(), "_jumpcheck_%s.html" % ch)
io.open(tmp, "w", encoding="utf-8").write(out_html)

cmd = [CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--window-size=1440,1000",
       "--virtual-time-budget=4000", "--dump-dom", "file:///" + tmp.replace("\\", "/")]
res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
dom = res.stdout or ""
m = re.search(r'<div id="jumpout">(.*?)</div>', dom, re.S)
if not m:
    print("没拿到结果（dump 长度 %d）" % len(dom))
    print((res.stderr or "")[:800])
else:
    for part in m.group(1).replace("JUMPSKIP||", "").replace("||END", "").split(" ;; "):
        print("  " + part.strip())
