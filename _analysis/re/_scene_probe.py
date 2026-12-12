# -*- coding: utf-8 -*-
"""看某个场景的 PC 待填行 与 该场景 PS 区间里的编号行，前几行对比（判断是不是整场没填）。"""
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
NAME = sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 12

h = io.open(os.path.join(AN, "quiz6", CH + ".html"), encoding="utf-8").read()
d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
ans = {}
for line in io.open(os.path.join(ROOT, "_answer", "quiz6", "scene6_%s.tsv" % CH), encoding="utf-8"):
    c = line.rstrip("\n").split("\t")
    if len(c) >= 11 and c[3].isdigit() and c[5].strip().isdigit():
        ans[int(c[3])] = int(c[5])
s = next(x for x in d["scenes"] if x["title"] == NAME)
print("场景 %s  PS[%d:%d]  PC[%d:%d]" % (NAME, s["ps_at"], s["ps_end"], s["pc_at"], s["pc_end"]))
print("\n-- PS 区间里带编号的行 --")
for r in [x for x in d["ps"][s["ps_at"]:s["ps_end"]] if x.get("n")][:N]:
    print("  PS%-5d rec=%-5s %-10s %s" % (r["n"], r["rec"], r["vid"], r["text"][:48].replace("\n", "⏎")))
print("\n-- PC 区间里待填的行 --")
k = 0
for i in range(s["pc_at"], min(len(d["pc"]), s["pc_end"])):
    p = d["pc"][i]
    if not p["mapped"]:
        continue
    print("  行%-5d 填=%-6s %s" % (i + 1, ans.get(i + 1, "-"), p["text"][:48].replace("\n", "⏎")))
    k += 1
    if k >= N:
        break
