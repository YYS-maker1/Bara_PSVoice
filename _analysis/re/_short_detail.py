# -*- coding: utf-8 -*-
"""把每条 CMPTXT 和紧随其后的 SHORTDBG/REC2/REC2B 对齐，专门看短句为什么没认出来。

用法： py _analysis\\re\\_short_detail.py "「え？」" "「…………」"
"""
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
TEXTS = sys.argv[1:] or ["「…………」"]
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")

lines = io.open(LOG, encoding="utf-8", errors="replace").read().splitlines()
print("日志 %d 行" % len(lines))
shown = 0
for i, line in enumerate(lines):
    c = line.split("\t")
    if len(c) < 4 or c[1] != "CMPTXT":
        continue
    txt = c[3].strip()
    if txt not in TEXTS:
        continue
    ctx = []
    for j in range(i + 1, min(len(lines), i + 8)):
        q = lines[j].split("\t")
        if len(q) < 2:
            continue
        if q[1] in ("SHORTDBG", "REC2", "REC2B", "CMPTXT"):
            if q[1] == "CMPTXT":
                break
            ctx.append("      %-9s %s" % (q[1], q[3][:100]))
    print("\n  %s ms=%s %r" % ("✗" if not any("REC2" in x for x in ctx) else "✓", c[0], txt))
    for x in ctx:
        print(x)
    shown += 1
    if shown >= 8:
        break
