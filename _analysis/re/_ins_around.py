# -*- coding: utf-8 -*-
"""看插入行附近：编号是否连续、正文是否重复、旧答案落在哪。"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(AN, "quiz6")

ch = sys.argv[1] if len(sys.argv) > 1 else "0103"
lo, hi = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (1885, 1935)

html = open(os.path.join(OUT, ch + ".html"), encoding="utf-8").read()
data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))
pc, pre = data["pc"], data["pre"]

print("== %s 行 %d..%d ==" % (ch, lo, hi))
for i in range(lo, hi):
    r = pc[i]
    p = pre.get(str(i))
    print("%5d pre=%-14s %-5s %-6s | %s"
          % (i, p, r["kind"], r.get("speaker") or "-", r["text"].replace("\n", "⏎")[:52]))

# 同一章里正文重复的行
from collections import defaultdict
by = defaultdict(list)
for i, r in enumerate(pc):
    by[r["text"]].append(i)
print("\n== 重复正文（前 12 组）==")
k = 0
for t, ids in by.items():
    if len(ids) > 1 and any(pc[i]["kind"] in ("line", "psych") for i in ids):
        print("  %s\n      %s   pre=%s" % (t.replace("\n", "⏎")[:50], ids, [pre.get(str(i)) for i in ids]))
        k += 1
        if k >= 12:
            break
