# -*- coding: utf-8 -*-
"""在几个日志里统计某个短句：合成多少次、识别出多少次、识别成什么。

用法： py _analysis\\re\\_short_hist.py "「え？」"
"""
import collections
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
T = sys.argv[1] if len(sys.argv) > 1 else "「え？」"
t = os.environ["TEMP"]
LOGS = ["JPVoice.log.bak-bt-20261211-134412", "JPVoice.log.bak-chvol-20261211-171546",
        "JPVoice.log.bak-native1test", "JPVoice.log"]

for name in LOGS:
    p = os.path.join(t, name)
    if not os.path.exists(p):
        continue
    seen = hit = 0
    hits = collections.Counter()
    pend = False
    for line in io.open(p, encoding="utf-8", errors="replace"):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 4 and c[1] == "CMPTXT":
            pend = (c[3].strip() == T)
            if pend:
                seen += 1
            continue
        if pend:
            if c[1] in ("REC2", "REC2B"):
                hit += 1
                m = [x for x in c[3].split() if x.startswith(("chap=", "rec=", "vid="))]
                hits[" ".join(m)] += 1
                pend = False
            elif c[1] == "COMPOSE":
                pend = False
    print("%-42s 合成 %4d  识别 %4d   %s" % (name, seen, hit, dict(hits.most_common(3))))
