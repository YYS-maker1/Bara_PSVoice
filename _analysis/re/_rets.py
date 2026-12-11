"""_rets.py — 看"每一新行是由哪个调用点合成出来的"（COMPOSE 日志里的 ret=）。

用途：自动翻页和鼠标点击如果走的是不同的入口，`ret` 就会不一样。
用法：python _analysis\\re\\_rets.py [最后N行=14]
"""
import bisect
import collections
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
n_tail = int(sys.argv[1]) if len(sys.argv) > 1 else 14

comps, recs = [], []
for ln in open(LOG, encoding="utf-8", errors="replace"):
    p = ln.split("\t")
    if len(p) < 4 or not p[0].isdigit():
        continue
    t = int(p[0])
    if p[1] == "COMPOSE":
        m = re.search(r"ret=([0-9A-F]+)", p[3])
        if m:
            comps.append((t, m.group(1)))
    elif p[1] == "REC2":
        m = re.search(r"chap=(\d+) rec=(\d+)", p[3])
        if m:
            recs.append((t, int(m.group(1)), int(m.group(2))))

lines, last = [], None
for t, c, r in recs:
    if (c, r) != last:
        last = (c, r)
        lines.append((t, c, r))
ct = [c[0] for c in comps]
print("新行 %d 条，COMPOSE %d 条" % (len(lines), len(comps)))
by = collections.Counter()
for t, c, r in lines:
    i = bisect.bisect_left(ct, t)
    rets = []
    while i < len(comps) and comps[i][0] <= t + 160:
        rets.append(comps[i][1])
        i += 1
    for x in set(rets):
        by[x] += 1
print("--- 每个 ret 覆盖多少新行 ---")
for k, v in by.most_common(12):
    print("  ret=%s  %d/%d" % (k, v, len(lines)))
print("--- 最后 %d 行 ---" % n_tail)
for t, c, r in lines[-n_tail:]:
    i = bisect.bisect_left(ct, t)
    rets = []
    while i < len(comps) and comps[i][0] <= t + 160:
        rets.append(comps[i][1])
        i += 1
    print("  %8d chap=%d rec=%-4d rets=%s" % (t, c, r, rets))
