# -*- coding: utf-8 -*-
"""查某个语音ID（或某章一段行号）落在哪些行上，并打印这些行的正文。"""
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
AN = os.path.abspath(os.path.join(HERE, ".."))
CH = sys.argv[1]
arg = sys.argv[2]

cache = {}


def page(ch):
    if ch not in cache:
        h = io.open(os.path.join(AN, "quiz6", ch + ".html"), encoding="utf-8").read()
        cache[ch] = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
    return cache[ch]


rv = []
for line in io.open(os.path.join(ROOT, "JPVoice.recvoice"), encoding="utf-8"):
    if line.startswith("#"):
        continue
    c = line.rstrip("\n").split("\t")
    if len(c) >= 3:
        rv.append((int(c[0]), int(c[1]), c[2]))

if arg.isdigit():
    lo, hi = int(arg), int(sys.argv[3]) + 1 if len(sys.argv) > 3 else int(arg) + 6
    d = page(CH)
    m = {(c, r): v for c, r, v in rv}
    for i in range(lo - 1, min(hi - 1, len(d["pc"]))):
        print("  行%-5d vid=%-10s %s" % (i + 1, m.get((int(CH), i), "-"),
                                        d["pc"][i]["text"][:44].replace("\n", "⏎")))
else:
    d = page(CH)
    for c, r, v in rv:
        if v == arg:
            print("  %d 行%-5d %s" % (c, r + 1, d["pc"][r]["text"][:44].replace("\n", "⏎") if c == int(CH) else ""))
