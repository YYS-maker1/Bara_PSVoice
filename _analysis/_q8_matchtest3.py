# -*- coding: utf-8 -*-
"""试验：quiz8 的自动匹配 —— 只比"引号里的内容"（「」与『』视为同一种）。"""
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
    """取第一对引号里的内容（没有引号 → 返回 None）"""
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
    # 引号里还有引号（嵌套）也去掉，统一比较
    return "".join(c for c in core if c not in OPEN + CLOSE)


pc_by_ch = defaultdict(list)
for r in csv.reader(open(os.path.join(Q7, "lines_all.tsv"), encoding="utf-8"), delimiter="\t"):
    if r[0] == "chap":
        continue
    pc_by_ch[int(r[0])].append(r)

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

tot = [0, 0, 0, 0, 0]     # pc, uniq, multi, miss, noquote
for ch in sorted(pc_by_ch):
    ps = ps_by_ch.get(ch, [])
    bykey = defaultdict(list)
    for r in ps:
        if r.get("n"):
            k = quote_core(r.get("text", ""))
            if k:
                bykey[k].append(r["n"])
    u = d2 = miss = nq = 0
    for r in pc_by_ch[ch]:
        core = quote_core(r[3])
        if not core:
            nq += 1
            continue
        nums = bykey.get(core, [])
        if len(nums) == 1:
            u += 1
        elif len(nums) > 1:
            d2 += 1
        else:
            miss += 1
    n = len(pc_by_ch[ch])
    print("%-5s | PC %4d | 唯一 %4d | 多份 %4d | 没命中 %4d | 无引号 %4d"
          % (ch, n, u, d2, miss, nq))
    tot[0] += n; tot[1] += u; tot[2] += d2; tot[3] += miss; tot[4] += nq
print("合计 | PC %d | 唯一 %d | 多份 %d | 没命中 %d | 无引号 %d"
      % tuple(tot))
print("引号内命中率 = %.1f%%" % (100.0 * (tot[1] + tot[2]) / tot[0]))
