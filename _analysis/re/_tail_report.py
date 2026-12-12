# -*- coding: utf-8 -*-
"""看日志最新一段：最近 800 行里每个 CMPTXT 后面有没有 REC2/REC2B，识别成了什么。

用法： py _analysis\\re\\_tail_report.py [最近多少行]
"""
import collections
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
N = int(sys.argv[1]) if len(sys.argv) > 1 else 800
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")

lines = io.open(LOG, encoding="utf-8", errors="replace").read().splitlines()
print("日志 %d 行，取最后 %d 行" % (len(lines), N))
tail = lines[-N:]

c = collections.Counter()
for l in tail:
    p = l.split("\t")
    if len(p) >= 2:
        c[p[1]] += 1
print("标签：", dict(c.most_common()))

# 把 CMPTXT 与随后的 REC2/REC2B 配对
out = []
i = 0
while i < len(tail):
    p = tail[i].split("\t")
    if len(p) >= 4 and p[1] == "CMPTXT":
        txt = p[3]
        j = i + 1
        got = None
        while j < len(tail) and j <= i + 4:
            q = tail[j].split("\t")
            if len(q) >= 4 and q[1] in ("REC2", "REC2B"):
                got = (q[1], q[3])
                break
            if len(q) >= 2 and q[1] == "CMPTXT":
                break
            j += 1
        out.append((txt, got))
        i = j + 1
    else:
        i += 1

print("\n最近 %d 句的识别情况：" % len(out))
for txt, got in out[-40:]:
    if got:
        print("  ✓ %-34s %s" % (txt.strip()[:34], got[1][:70]))
    else:
        print("  ✗ %-34s （没认出来）" % txt.strip()[:34])
