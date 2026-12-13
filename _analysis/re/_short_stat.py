# -*- coding: utf-8 -*-
"""统计日志里短台词到底有没有被识别：给几个文本，看 CMPTXT 之后有没有 REC2/REC2B。

用法： py _analysis\\re\\_short_stat.py "「え？」" "「はい」"
"""
import collections
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
TEXTS = sys.argv[1:] or ["「え？」", "「はい」", "「……え？」"]

want = {}
for t in TEXTS:
    want[t] = collections.Counter()

pend = None
with io.open(LOG, encoding="utf-8", errors="replace") as f:
    for line in f:
        c = line.rstrip("\n").split("\t")
        if len(c) >= 4 and c[1] == "CMPTXT":
            txt = c[3].strip()
            pend = txt if txt in want else None
            if pend:
                want[pend]["合成"] += 1
            continue
        if pend:
            if c[1] in ("REC2", "REC2B"):
                want[pend][c[1]] += 1
                pend = None
            elif c[1] in ("RECMAT", "COMPOSE") and c[1] == "COMPOSE":
                # 连续 compose 来了，说明上一句没有 REC2
                want[pend]["未识别"] += 1
                pend = None
for t, cnt in want.items():
    print("%-12s %s" % (t, dict(cnt)))
