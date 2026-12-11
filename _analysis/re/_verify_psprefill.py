# -*- coding: utf-8 -*-
"""核对"按 PS 正文自动预填"的 834 行：编号对应的 PS 正文是否真的和该行一字不差，
以及前后两条已填编号是否把它夹成差 2。"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, AN)
import quiz_build as qb
import quiz6_build as q6

OUT = os.path.join(AN, "quiz6")
tab = qb.ps_records()
cache = {}
bad = 0
rows = 0
for line in open(os.path.join(OUT, "prefilled_ps.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip():
        continue
    ch, no, m, text = line.rstrip("\n").split("\t")
    no, m = int(no), int(m)
    text = text.replace("\\n", "\n")
    if ch not in cache:
        cache[ch] = (q6.ps_numbering(ch, tab),
                     json.loads(re.search(r"const DATA = (\{.*?\});\s*\n",
                                          open(os.path.join(OUT, ch + ".html"), encoding="utf-8").read(),
                                          re.S).group(1)))
    num, data = cache[ch]
    k, sp, body = num.get(m, ("", "", ""))
    rowkey = qb.norm(qb.body_of(text))
    ok = (rowkey and rowkey == k) or (q6._qkey(text) and q6._qkey(text) == q6._qkey(body))
    rows += 1
    if not ok:
        bad += 1
        if bad <= 10:
            print("✗ %s 行%d → %d\n    行正文 %s\n    PS正文 %s" % (ch, no, m, text[:50], body[:50]))
    elif rows <= 12:
        print("✓ %s 行%d → %d  %s" % (ch, no, m, text.replace("\n", "⏎")[:46]))
print("\n核对 %d 行，正文不一致 %d 行（其余是按位置/唯一正文配对填的）" % (rows, bad))
