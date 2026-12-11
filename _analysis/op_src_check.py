# -*- coding: utf-8 -*-
"""比较 PC `spt/op.spt` 与 PSP 的各个候补脚本（op / op_bg_test / 0102_2），
   看哪一份才是"序章的 PSP 版"：完全相同文本的条数、带语音 ID 的条数。"""
import collections
import os
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
sys.path.insert(0, os.path.join(ROOT, "_analysis"))
import quiz_build as qb
import quiz5_build as q5

qb.spt_records = q5.spt_records_relaxed
names = qb.ps_speakers(qb.ps_records())
units = q5.chapter_units("op", names)
uk = collections.Counter(u["key"] for u in units if u["key"])

tab = collections.defaultdict(list)
for line in open(os.path.join(ROOT, "_analysis", "psp_pairs.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 5 or p[0] == "file":
        continue
    tab[p[0]].append((int(p[1]), p[3].strip(), p[4].replace("\\n", "\n")))

for f in ("op", "op_bg_test", "0102_2", "0102", "ed", "special"):
    rows = tab.get(f) or []
    keys = []
    for rec, vid, text in rows:
        sp, body, kind = qb.ps_info(text)
        k = qb.norm(body)
        if k:
            keys.append((rec, vid, k, text))
    exact = [k for *_, k, _t in [(a, b, c, d) for a, b, c, d in keys] if k in uk]
    vids = sum(1 for r in keys if r[1])
    print("%-11s 行%4d 有文本%4d 与PC序章完全相同%4d（其中带语音ID %d）"
          % (f, len(rows), len(keys), len(exact),
             sum(1 for r in keys if r[1] and r[2] in uk)))
