"""_domsig.py — 在 headless Chrome dump 的 DOM 里找某句话，打印它所在 tr 的 class 与行号。

用法：
    py _analysis\\re\\_domsig.py _analysis\\_dom.html 仕方ないなあ
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
path = sys.argv[1]
needle = sys.argv[2]
h = io.open(path, encoding="utf-8", errors="replace").read()
# 只看右侧（PC）那张表：左栏（PS）也有同样的台词，先出现
k = h.find('id="tb-pc"')
if k > 0:
    h = h[k:]
i = h.find(needle)
print("含有该句：", i > 0)
if i < 0:
    raise SystemExit(0)
seg = h[max(0, i - 600):i + 300]
off = 600 if i >= 600 else i
m = None
for m2 in re.finditer(r'<tr class="([^"]*)" id="pc-(\d+)"', seg):
    if m2.start() < off:
        m = m2
if m:
    print("所在 tr：class=%r  id=%s（显示行号 %d）" % (m.group(1), m.group(2), int(m.group(2)) + 1))
else:
    print("没在 pc- 行里找到；附近内容：")
    print(seg[-300:])
