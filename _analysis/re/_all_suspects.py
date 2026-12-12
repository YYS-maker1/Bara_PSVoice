# -*- coding: utf-8 -*-
"""_all_suspects.py — 把所有"可疑答案"汇总成一张表（含最佳候选与是否被占用）。

可疑 = ①同号异文；②与所填编号的 PS 正文相似度 <0.6。
输出：屏幕表格 + _analysis\\re\\_suspects.tsv（章 行号 现填 相似度 建议 依据）
"""
import collections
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
OUT = os.path.join(HERE, "_suspects.tsv")

CHS = ["0102", "0103", "0104", "0105", "0106", "0107", "0304", "0305", "0306", "0307",
       "0405", "0406", "0407", "0506", "0507", "0607"]


def qk(t):
    s = (t or "").replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return s.replace("『", "「").replace("』", "」")


def sim(a, b):
    a, b = qk(a), qk(b)
    return 0.0 if not a or not b else difflib.SequenceMatcher(None, a, b).ratio()


rows = []
for ch in CHS:
    h = io.open(os.path.join(AN, "quiz6", ch + ".html"), encoding="utf-8").read()
    d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
    pc, ps = d["pc"], d["ps"]
    psrows = [(r["n"], r["text"]) for r in ps if r.get("n")]
    bmap = dict(psrows)
    ans, who = {}, collections.defaultdict(list)
    for line in io.open(os.path.join(ROOT, "_answer", "quiz6", "scene6_%s.tsv" % ch), encoding="utf-8"):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 11 and c[3].isdigit() and c[5].strip().isdigit():
            no, n = int(c[3]), int(c[5])
            ans[no] = n
            who[n].append(no)
    for no, n in sorted(ans.items()):
        t = pc[no - 1]["text"]
        s = sim(t, bmap.get(n, ""))
        conflict = len(who[n]) > 1 and len({qk(pc[x - 1]["text"]) for x in who[n]}) > 1
        if s >= 0.6 and not conflict:
            continue
        cand = sorted(((x, sim(t, pt)) for x, pt in psrows), key=lambda z: -z[1])[:6]
        best = [(x, sc) for x, sc in cand if x != n and not who[x] and sc >= 0.85]
        if best:
            sug = "%d (%.2f)" % (best[0][0], best[0][1])
        elif cand and cand[0][1] >= 0.85:
            sug = "同号复用(%d 已是正主)" % cand[0][0]
        else:
            sug = "建议清空"
        why = "同号异文" if conflict else "低相似"
        rows.append((ch, no, n, "%.2f" % s, sug, why, t[:40].replace("\n", "⏎")))
        print("%-5s 行%-5d 现=%-5d 相似 %-5.2f %-16s %-6s %s"
              % (ch, no, n, s, sug, why, t[:30].replace("\n", "⏎")))
io.open(OUT, "w", encoding="utf-8", newline="\n").write(
    "章\t行号\t现填\t相似度\t建议\t依据\t正文\n" +
    "\n".join("\t".join(map(str, r)) for r in rows) + "\n")
print("\n共 %d 条可疑，明细 %s" % (len(rows), OUT))
