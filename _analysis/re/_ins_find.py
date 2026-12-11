# -*- coding: utf-8 -*-
"""某段正文在 quiz6 里出现几次、分别在哪、预填是什么。"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(AN, "quiz6")

ch = sys.argv[1]
needle = sys.argv[2]
html = open(os.path.join(OUT, ch + ".html"), encoding="utf-8").read()
data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))
pc, pre = data["pc"], data["pre"]
for i, r in enumerate(pc):
    if needle in r["text"]:
        print("%5d pre=%-12s %-5s %-6s | %s" % (i, pre.get(str(i)), r["kind"], r.get("speaker") or "-",
                                                r["text"].replace("\n", "⏎")[:70]))
