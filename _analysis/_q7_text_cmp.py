# -*- coding: utf-8 -*-
"""比较：实机屏上文本（observed_text_raw.tsv） vs 问卷表（JPVoice.recs）"""
import csv

recs = set()
for l in open("JPVoice.recs", encoding="utf-8", errors="replace"):
    if l.startswith("#"):
        continue
    p = l.rstrip("\n").split("\t")
    if len(p) >= 3:
        recs.add(p[2])

raw = list(csv.reader(open(r"_analysis/quiz7/observed_text_raw.tsv", encoding="utf-8"),
                      delimiter="\t"))[1:]

OPEN = "「『\""


def strip_spk(s):
    """去掉开头的说话人名（到第一个引号之前，最多 8 字）"""
    for i, ch in enumerate(s[:9]):
        if ch in OPEN:
            return s[i:]
    return s


hit = 0
miss = []
for r in raw:
    t = r[3]
    if t in recs or strip_spk(t) in recs:
        hit += 1
    else:
        miss.append(t)

print("recs 不同文本: %d" % len(recs))
print("实机屏上文本: %d" % len(raw))
print("能在问卷表里找到: %d (%.1f%%)" % (hit, 100.0 * hit / max(1, len(raw))))
print("找不到（问卷缺的候选）: %d" % len(miss))
for t in miss[:20]:
    print("   ", repr(t[:60]))
