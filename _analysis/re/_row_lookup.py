# -*- coding: utf-8 -*-
"""查一行：页面里的属性、答案、recvoice、以及上下的编号；顺便看 PS 侧候选。

用法： py _analysis\\re\\_row_lookup.py 0105 370 385
"""
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CH = sys.argv[1]
LO = int(sys.argv[2])
HI = int(sys.argv[3]) if len(sys.argv) > 3 else LO + 8

h = io.open(os.path.join(AN, "quiz6", CH + ".html"), encoding="utf-8").read()
d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
pc, pre, ps = d["pc"], d["pre"], d["ps"]
psmap = {r["n"]: r for r in ps if r.get("n")}
ans = {}
for line in io.open(os.path.join(ROOT, "_answer", "quiz6", "scene6_%s.tsv" % CH), encoding="utf-8"):
    c = line.rstrip("\n").split("\t")
    if len(c) >= 11 and c[3].isdigit():
        ans[int(c[3])] = (c[5].strip(), c[7].strip(), c[9].strip())
rv = {}
for line in io.open(os.path.join(ROOT, "JPVoice.recvoice"), encoding="utf-8"):
    if line.startswith("#"):
        continue
    c = line.rstrip("\n").split("\t")
    if len(c) >= 3 and int(c[0]) == int(CH):
        rv[int(c[1])] = c[2]
recs = set()
for line in io.open(os.path.join(ROOT, "JPVoice.recs"), encoding="utf-8"):
    if line.startswith("#"):
        continue
    c = line.rstrip("\n").split("\t")
    if len(c) >= 3 and int(c[0]) == int(CH):
        recs.add(int(c[1]))

print("== %s 行 %d..%d ==" % (CH, LO, HI))
for no in range(LO, HI + 1):
    if not (1 <= no <= len(pc)):
        continue
    p = pc[no - 1]
    a = ans.get(no)
    num = a[0] if a else None
    q = psmap.get(num) if num else None
    print("%4d 填=%-5s vid=%-9s rv[%-4d]=%-9s recs=%s  %-5s mapped=%-5s native=%-5s state=%-6s pre=%s"
          % (no, num or "-", a[1] if a else "-", no - 1, rv.get(no - 1, "（无）"),
             "有" if (no - 1) in recs else "无",
             p["kind"], p["mapped"], p["native"], p["state"], pre.get(str(no - 1))))
    print("      %s" % p["text"].replace("\n", "⏎")[:72])
    if q:
        print("      PS %s rec=%s %s" % (num, q["rec"], q["text"].replace("\n", "⏎")[:60]))
