# -*- coding: utf-8 -*-
"""试验：用「实机 PC 播出的语音 id」去对 quiz6 的 PS 行 vid，命中率如何。"""
import csv
import glob
import json
import os
import re
from collections import defaultdict

ROOT = r"D:\Cyc Rose\Bara_re"
Q6 = os.path.join(ROOT, "_analysis", "quiz6")
Q7 = os.path.join(ROOT, "_analysis", "quiz7")

# 观测行：chap rec speaker text pc_vid
obs_by_ch = defaultdict(list)
for r in csv.reader(open(os.path.join(Q7, "lines_all.tsv"), encoding="utf-8"), delimiter="\t"):
    if r[0] == "chap":
        continue
    obs_by_ch[int(r[0])].append(r)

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

tot_native = 0
tot_hit = 0
tot_ps_vid = 0
for ch in sorted(obs_by_ch):
    ps = ps_by_ch.get(ch, [])
    vid2n = defaultdict(list)
    for r in ps:
        if r.get("vid"):
            vid2n[r["vid"]].append(r.get("n"))
    nat = [r for r in obs_by_ch[ch] if r[4]]
    hit = sum(1 for r in nat if vid2n.get(r[4]))
    tot_native += len(nat)
    tot_hit += hit
    tot_ps_vid += len(vid2n)
    print("%-5s 原生行 %4d | 按 vid 能在 PS 找到 %4d (%.0f%%) | PS 带 vid 的唯一 %d"
          % (ch, len(nat), hit, 100.0 * hit / max(1, len(nat)), len(vid2n)))
print("合计 原生行 %d | vid 命中 %d (%.1f%%)" % (tot_native, tot_hit, 100.0 * tot_hit / max(1, tot_native)))
