# -*- coding: utf-8 -*-
"""在 JPVoice.log 里找某段文字附近的日志（看那一行到底有没有被识别/播放）。

用法： py _analysis\\re\\_log_near.py "辛いでしょう" [上下文行数]
"""
import collections
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
NEEDLE = sys.argv[1]
CTX = int(sys.argv[2]) if len(sys.argv) > 2 else 25
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")

ring = collections.deque(maxlen=CTX)
after = 0
hits = 0
out = []
with io.open(LOG, encoding="utf-8", errors="replace") as f:
    for line in f:
        if NEEDLE in line and ("CMPTXT" in line or "REC2" in line or "AV-" in line):
            hits += 1
            after = CTX
            out.append("=== 命中第 %d 处 ===" % hits)
            out.extend(x.rstrip("\n") for x in ring)
            out.append(">>> " + line.rstrip("\n"))
            continue
        if after > 0:
            out.append("    " + line.rstrip("\n"))
            after -= 1
        ring.append(line)
print("命中 %d 处，最后 3 处：" % hits)
# 只打印最后 3 处
blocks = []
cur = None
for l in out:
    if l.startswith("=== 命中"):
        cur = [l]
        blocks.append(cur)
    elif cur is not None:
        cur.append(l)
for b in blocks[-3:]:
    for l in b:
        print("  " + l[:150])
    print()
