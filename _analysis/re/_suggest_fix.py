# -*- coding: utf-8 -*-
"""_suggest_fix.py — 给"可疑答案"提候选：这一行的正文在 PS 里最像哪几条，现在谁在用。

用法： py _analysis\\re\\_suggest_fix.py 章 行号 [行号...]
"""
import difflib
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
AN = os.path.abspath(os.path.join(HERE, ".."))
CH = sys.argv[1]
NOS = [int(x) for x in sys.argv[2:]]
BAN = "「」『』（）()\u3000 \r\n\t…―—－-〜~!！?？、。,.・:："


def qk(t):
    s = (t or "").replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return s.replace("『", "「").replace("』", "」")


h = io.open(os.path.join(AN, "quiz6", CH + ".html"), encoding="utf-8").read()
d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
pc, ps = d["pc"], d["ps"]
psrows = [(r["n"], r["rec"], r["text"]) for r in ps if r.get("n")]
ans, who = {}, {}
for line in io.open(os.path.join(ROOT, "_answer", "quiz6", "scene6_%s.tsv" % CH), encoding="utf-8"):
    c = line.rstrip("\n").split("\t")
    if len(c) >= 11 and c[3].isdigit() and c[5].strip().isdigit():
        ans[int(c[3])] = int(c[5])
        who.setdefault(int(c[5]), []).append(int(c[3]))

for no in NOS:
    t = pc[no - 1]["text"]
    print("\n行%-5d 现在填的是 %s   %s" % (no, ans.get(no, "(空)"), t[:60].replace("\n", "⏎")))
    scored = sorted(((difflib.SequenceMatcher(None, qk(t), qk(pt)).ratio(), n, rec, pt)
                     for n, rec, pt in psrows), reverse=True)[:4]
    for s, n, rec, pt in scored:
        used = who.get(n, [])
        print("   %-4d 相似 %.2f  rec=%-5s 被 %s 用   %s"
              % (n, s, rec, ("行" + ",".join(map(str, used))) if used else "—", pt[:44].replace("\n", "⏎")))
