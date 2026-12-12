# -*- coding: utf-8 -*-
"""看 PS 侧编号 1500~1506 / 1416~1421 是什么，以及「……はい」在 PS 里的编号。"""
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
CH = sys.argv[1] if len(sys.argv) > 1 else "0102"
h = io.open(os.path.join(AN, "quiz6", CH + ".html"), encoding="utf-8").read()
d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
ps = d["ps"]
nums = [(r["n"], r["rec"], r["vid"], r["text"]) for r in ps if r.get("n")]
print("PS 行数 %d，有编号 %d，编号范围 %s..%s" % (len(ps), len(nums), nums[0][0], nums[-1][0]))
d = {n: (rec, vid, t) for n, rec, vid, t in nums}
for n in list(range(1500, 1507)) + list(range(1416, 1422)):
    if n in d:
        rec, vid, t = d[n]
        print("  %4d rec=%-6s %-10s %s" % (n, rec, vid, t[:48].replace("\n", "⏎")))
print("\nPS 里正文含「……はい」的行：")
for n, rec, vid, t in nums:
    if t.strip() == "「……はい」":
        print("  %4d rec=%-6s %-10s %s" % (n, rec, vid, t[:40]))
print("\nPS 里正文含「おっと！」的行：")
for n, rec, vid, t in nums:
    if "おっと" in t:
        print("  %4d rec=%-6s %-10s %s" % (n, rec, vid, t[:40]))
