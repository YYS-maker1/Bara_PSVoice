# -*- coding: utf-8 -*-
"""核对用户改过的几处：新编号的 PS 正文、相似度、是否还有人共用。"""
import difflib
import io
import json
import os
import re
import sys
import collections

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

CASES = [("0105", 727, 665), ("0105", 2472, 904), ("0103", 1931, 353),
         ("0507", 159, None), ("0304", 567, None)]


def qk(t):
    s = (t or "").replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return s.replace("『", "「").replace("』", "」")


for ch, no, want in CASES:
    h = io.open(os.path.join(AN, "quiz6", ch + ".html"), encoding="utf-8").read()
    d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
    ps = {r["n"]: r for r in d["ps"] if r.get("n")}
    ans, who = {}, collections.defaultdict(list)
    for line in io.open(os.path.join(ROOT, "_answer", "quiz6", "scene6_%s.tsv" % ch), encoding="utf-8"):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 11 and c[3].isdigit() and c[5].strip().isdigit():
            no_, n = int(c[3]), int(c[5])
            ans[no_] = n
            who[n].append(no_)
    cur = ans.get(no)
    txt = d["pc"][no - 1]["text"]
    if cur is None:
        print("%s 行%-5d 已清空 %s" % (ch, no, "✓" if want is None else "（预期 %d）" % want))
        continue
    q = ps.get(cur)
    s = difflib.SequenceMatcher(None, qk(txt), qk(q["text"])).ratio() if q else 0
    print("%s 行%-5d → %-5d 相似 %.2f  %-5s 共用 %s  PS[%s] %s"
          % (ch, no, cur, s, "✓" if want == cur else ("预期 %s" % want),
             who[cur], q["vid"] if q else "-", (q["text"][:44].replace("\n", "⏎") if q else "NONE")))
