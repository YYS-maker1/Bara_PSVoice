"""_domrows.py — 从 headless Chrome 的 DOM dump 里打印 PC 侧某几行（行号、class、文字）。

用法：
    py _analysis\\re\\_domrows.py _analysis\\_dom.html 2111 2117
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
path = sys.argv[1]
lo, hi = int(sys.argv[2]), int(sys.argv[3])
h = io.open(path, encoding="utf-8", errors="replace").read()
k = h.find('id="tb-pc"')
if k > 0:
    h = h[k:]
pat = re.compile(r'<tr class="([^"]*)" id="pc-(\d+)"[^>]*>(.*?)</tr>', re.S)
want = {n - 1 for n in range(lo, hi + 1)}
for m in pat.finditer(h):
    no = int(m.group(2))
    if no not in want:
        continue
    txt = re.sub(r"<[^>]+>", "", m.group(3))
    print("行%-5d class=%-10r %s" % (no + 1, m.group(1), txt[:52]))
