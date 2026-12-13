# -*- coding: utf-8 -*-
"""在日志里找「先生……？」被 compose 出来的每一次，看当时匹配到哪个 rec、有没有真的播。

只统计"正常推进"的那几次（REC2，不是 REC2B 的履历整屏重刷）。
"""
import collections, io, os, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
NEEDLE = "「先生……？」"

rows = []
ring = collections.deque(maxlen=8)
pending = None
with open(LOG, "rb") as f:
    for raw in f:
        t = raw.decode("utf-8", "replace").rstrip("\r\n")
        parts = t.split("\t")
        tag = parts[1] if len(parts) > 2 else ""
        if NEEDLE in t and tag == "CMPTXT":
            pending = list(ring) + [t]
            ring.clear()
            continue
        if pending is not None:
            pending.append(t)
            if tag in ("REC2", "REC2B", "AV-PLAY", "BL-MARK", "RECCONT") or "PLAY" in tag.upper():
                if len(pending) >= 2 and any("REC2" in x for x in pending):
                    rows.append(list(pending))
                    pending = None
                    continue
            if len(pending) > 6:
                rows.append(list(pending))
                pending = None
        ring.append(t)

print("命中组数", len(rows))
seen = collections.Counter()
for blk in rows:
    info = []
    for t in blk:
        if "\tREC2\t" in t or "\tREC2B\t" in t:
            info.append(t.split("\t", 2)[1] + " " + t.split("\t", 3)[-1][:70])
        elif "PLAY" in t:
            info.append(t[:110])
    key = tuple(info)
    seen[key] += 1

for k, c in seen.most_common(20):
    print("\n--- 出现 %d 次 ---" % c)
    for x in k:
        print("    ", x)
