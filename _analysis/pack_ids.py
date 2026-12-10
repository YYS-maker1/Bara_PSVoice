# -*- coding: utf-8 -*-
"""pack_ids.py — 统计发布包需要哪些 AFS 条目（map play=1 ∪ recvoice 有 ID）。"""
import os
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
idx = {}
for line in open(os.path.join(ROOT, "JPVoice.idx"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 2 and p[0]:
        idx[p[0]] = int(p[1])

map_ids, rv_ids = set(), set()
for line in open(os.path.join(ROOT, "JPVoice.map"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 3 and p[2] == "1" and p[1]:
        map_ids.add(p[1])
for line in open(os.path.join(ROOT, "JPVoice.recvoice"), encoding="utf-8"):
    if line.startswith("#"):
        continue
    p = line.rstrip("\n").split("\t")
    if len(p) >= 3 and p[2] and p[2] != "-":
        rv_ids.add(p[2])

all_ids = map_ids | rv_ids
missing = sorted(i for i in all_ids if i not in idx)
no_file = sorted(idx[i] for i in all_ids if i in idx
                 and not os.path.exists(os.path.join(ROOT, "_analysis", "ps2_voices", "%05d.ogg" % idx[i])))
entries = sorted({idx[i] for i in all_ids if i in idx})
print("map 用到的 ID      %d" % len(map_ids))
print("recvoice 用到的 ID %d" % len(rv_ids))
print("并集               %d" % len(all_ids))
print("只在 recvoice 里    %d" % len(rv_ids - map_ids))
print("idx 查不到的       %d %s" % (len(missing), missing[:10]))
print("ps2_voices 缺文件  %d %s" % (len(no_file), no_file[:10]))
print("需要的 AFS 条目    %d" % len(entries))
