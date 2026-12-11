# -*- coding: utf-8 -*-
"""PS 侧到底有几条这句？（vmc_pairs.tsv 里按正文找）"""
import io, os, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, "..", ".."))
TAB = os.path.join(AN, "_analysis", "vmc_pairs.tsv")

for ch, needle in (("0102", "先生……？"), ("0103", "だからどうか"), ("0103", "ばっかじゃないの")):
    print("\n=== %s 「%s」 ===" % (ch, needle))
    n = 0
    for line in open(TAB, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file":
            continue
        if p[0] != ch:
            continue
        text = p[6].replace("\\n", "\n")
        if needle in text:
            n += 1
            print("  rec=%-6s vid=%-10s %s" % (p[1], p[4], text.replace("\n", "⏎")[:70]))
    print("  共 %d 条" % n)
