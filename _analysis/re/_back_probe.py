# -*- coding: utf-8 -*-
"""看几个"倒退"的行：页面预填是多少分、旧答案是多少、导出填的是多少。"""
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
AN = os.path.abspath(os.path.join(HERE, ".."))
CH = sys.argv[1] if len(sys.argv) > 1 else "0102"
NOS = [int(x) for x in (sys.argv[2:] or ["80", "87", "204", "207", "344", "349", "538", "540"])]

h = io.open(os.path.join(AN, "quiz6", CH + ".html"), encoding="utf-8").read()
d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
pc, pre = d["pc"], d["pre"]
ans = {}
for line in io.open(os.path.join(ROOT, "_answer", "quiz6", "scene6_%s.tsv" % CH), encoding="utf-8"):
    c = line.rstrip("\n").split("\t")
    if len(c) >= 11 and c[3].isdigit():
        ans[int(c[3])] = (c[5], c[9])

# 旧答案（quiz5 那份）
old = {}
p = os.path.join(ROOT, "_answer", "scene_%s.tsv" % CH)
if os.path.exists(p):
    for line in io.open(p, encoding="utf-8", errors="replace"):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 10 and c[3].isdigit():
            old[int(c[3])] = c[5]

print("== %s ==" % CH)
for no in NOS:
    r = pc[no - 1]
    pr = pre.get(str(no - 1))
    print("行%-5d 导出=%-6s(score %-4s)  预填=%-14s  native=%s  %s"
          % (no, ans.get(no, ("-", "-"))[0], ans.get(no, ("-", "-"))[1],
             pr, r["state"], r["text"][:44].replace("\n", "⏎")))
