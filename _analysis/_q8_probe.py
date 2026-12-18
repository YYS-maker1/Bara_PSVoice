# -*- coding: utf-8 -*-
"""看 PS 行文本到底什么形态（有没有引号），以及按 kind 拆的命中率。"""
import csv
import glob
import json
import os
import re
from collections import defaultdict

ROOT = r"D:\Cyc Rose\Bara_re"
Q6 = os.path.join(ROOT, "_analysis", "quiz6")
Q7 = os.path.join(ROOT, "_analysis", "quiz7")
OPEN = "「『\"'"
CLOSE = "」』\"'"


def quote_core(s):
    s = s or ""
    i = None
    for k, ch in enumerate(s):
        if ch in OPEN:
            i = k
            break
    if i is None:
        return None
    j = None
    for k in range(len(s) - 1, i, -1):
        if s[k] in CLOSE:
            j = k
            break
    core = s[i + 1:j] if j is not None else s[i + 1:]
    core = core.replace("\r", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in core if c not in OPEN + CLOSE)


def kind_of(t):
    t = (t or "").lstrip()
    if t[:1] in "「『":
        return "line"
    if t[:1] in "（(":
        return "psych"
    return "nar"


obs = defaultdict(list)
for r in csv.reader(open(os.path.join(Q7, "lines_all.tsv"), encoding="utf-8"), delimiter="\t"):
    if r[0] == "chap":
        continue
    obs[int(r[0])].append(r)

# PS 3 行样例
for f in [os.path.join(Q6, "0102.html")]:
    s = open(f, encoding="utf-8").read()
    m = re.search(r"const DATA\s*=\s*", s)
    d, _ = json.JSONDecoder().raw_decode(s[m.end():])
    shown = 0
    for r in d["ps"]:
        if r.get("n") and shown < 8:
            print("PS n=%s vid=%s kind=%s text=%r" % (r.get("n"), r.get("vid"), r.get("kind"), r["text"][:60]))
            shown += 1
    print("ps kinds:", {k: sum(1 for r in d["ps"] if r.get("kind") == k) for k in ("line", "nar", "psych")})
    print("ps with quote count:", sum(1 for r in d["ps"] if quote_core(r["text"])))

# 按 pc kind 看：有引号没引号
for ch in sorted(obs)[:3]:
    ps = None
    for f in glob.glob(os.path.join(Q6, "*.html")):
        b = os.path.basename(f)
        if b == "index.html":
            continue
        s = open(f, encoding="utf-8").read()
        m = re.search(r"const DATA\s*=\s*", s)
        d, _ = json.JSONDecoder().raw_decode(s[m.end():])
        c = 1000 if d["chapter"] == "op" else int(d["chapter"])
        if c == ch:
            ps = d["ps"]
            break
    bykey = defaultdict(list)
    for r in ps:
        if r.get("n"):
            k = quote_core(r.get("text", ""))
            if k:
                bykey[k].append(r["n"])
    stats = defaultdict(lambda: [0, 0, 0])   # kind -> [total, core, hit]
    for r in obs[ch]:
        t = r[3]
        k = kind_of(t)
        core = quote_core(t)
        stats[k][0] += 1
        if core:
            stats[k][1] += 1
            if bykey.get(core):
                stats[k][2] += 1
    print(ch, {k: v for k, v in stats.items()})
