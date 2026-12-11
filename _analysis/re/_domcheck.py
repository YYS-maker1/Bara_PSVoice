"""_domcheck.py — 检查 headless Chrome dump 出来的 DOM：行类、输入框类、水蓝标记各有多少。

用法：
    py _analysis\\re\\_domcheck.py [dump.html] [章]
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = sys.argv[1] if len(sys.argv) > 1 else r"D:\Cyc Rose\Bara_re\_analysis\_dom.html"
h = io.open(p, encoding="utf-8", errors="replace").read()
print("dump 字节", len(h))
for k in ['class="maprow"', 'class="nativo"', 'class="narr"', 'skipnum',
          'input class="mapped"', 'class="mapped"', 'class="ok"', 'class="weak"']:
    print("  %-24s %d" % (k, h.count(k)))
rows = re.findall(r'<tr class="([^"]*)" id="pc-(\d+)"', h)
print("pc 行数", len(rows))
skip = [int(n) for c, n in rows if "skipnum" in c]
print("带 skipnum 的行数", len(skip), "前 10 个行号:", [n * 0 + int(n) + 1 for n in skip[:10]])
# 看 158-167 这几行的类
for c, n in rows:
    if 155 <= int(n) + 1 <= 168:
        print("  行%-5d class=%r" % (int(n) + 1, c))
