# -*- coding: utf-8 -*-
"""试验：quiz8 的自动匹配 —— 实机观测的 PC 行 ↔ quiz6 的 PS 行，看命中率。"""
import csv
import glob
import json
import os
import re
from collections import defaultdict

ROOT = r"D:\Cyc Rose\Bara_re"
Q6 = os.path.join(ROOT, "_analysis", "quiz6")
Q7 = os.path.join(ROOT, "_analysis", "quiz7")
PUNCT = "「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★"


def norm(s):
    s = (s or "").replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


# 观测行（PC 侧）
pc_by_ch = defaultdict(list)
for r in csv.reader(open(os.path.join(Q7, "lines_all.tsv"), encoding="utf-8"), delimiter="\t"):
    if r[0] == "chap":
        continue
    pc_by_ch[int(r[0])].append(r)          # chap rec speaker text pc avdry ...

# quiz6 的 PS 侧
ps_by_ch = {}
for f in glob.glob(os.path.join(Q6, "*.html")):
    b = os.path.basename(f)
    if b == "index.html":
        continue
    s = open(f, encoding="utf-8").read()
    m = re.search(r"const DATA\s*=\s*", s)
    if not m:
        continue
    d, _ = json.JSONDecoder().raw_decode(s[m.end():])
    ch = 1000 if d["chapter"] == "op" else int(d["chapter"])
    ps_by_ch[ch] = d["ps"]

print("章 | PC观测行 | PS行(带号) | 归一文本命中(唯1) | 命中(多份) | 没命中")
tot = [0, 0, 0, 0, 0]
for ch in sorted(pc_by_ch):
    ps = ps_by_ch.get(ch, [])
    bykey = defaultdict(list)
    for r in ps:
        if r.get("n"):
            bykey[norm(r.get("text", ""))].append(r["n"])
    u = d2 = miss = 0
    for r in pc_by_ch[ch]:
        t = norm(r[3])
        if not t:
            miss += 1
            continue
        nums = bykey.get(t, [])
        if len(nums) == 1:
            u += 1
        elif len(nums) > 1:
            d2 += 1
        else:
            miss += 1
    n = len(pc_by_ch[ch])
    print("%-5s | %6d | %6d | %6d | %6d | %6d" % (ch, n, sum(1 for x in ps if x.get("n")), u, d2, miss))
    tot[0] += n
    tot[1] += sum(1 for x in ps if x.get("n"))
    tot[2] += u
    tot[3] += d2
    tot[4] += miss
print("合计 | %6d | %6d | %6d | %6d | %6d" % tuple(tot))
print("命中率 = (唯1+多份)/PC = %.1f%%" % (100.0 * (tot[2] + tot[3]) / tot[0]))
