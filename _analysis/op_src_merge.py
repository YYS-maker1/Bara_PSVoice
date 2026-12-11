# -*- coding: utf-8 -*-
"""op 与 op_bg_test 的语音 ID 是否一致（同一条文本）。决定能不能安全合并。"""
import collections
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
sys.path.insert(0, os.path.join(ROOT, "_analysis"))
import quiz_build as qb

tab = collections.defaultdict(dict)      # file -> key -> set(vid)
for line in open(os.path.join(ROOT, "_analysis", "psp_pairs.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 5 or p[0] not in ("op", "op_bg_test"):
        continue
    vid = p[3].strip()
    if not vid:
        continue
    _sp, body, _k = qb.ps_info(p[4].replace("\\n", "\n"))
    k = qb.norm(body)
    if not k:
        continue
    tab[p[0]].setdefault(k, set()).add(vid)

a, b = tab["op"], tab["op_bg_test"]
both = set(a) & set(b)
diff = [k for k in both if a[k] != b[k]]
print("op 有语音的不同文本 %d 条；op_bg_test %d 条；两边都有 %d 条" % (len(a), len(b), len(both)))
print("两边 ID 不一致的 %d 条" % len(diff))
for k in diff[:10]:
    print("   %s  op=%s  bg_test=%s" % (k[:34], sorted(a[k]), sorted(b[k])))
print("只在 op 里带语音的 %d 条；只在 op_bg_test 里带语音的 %d 条"
      % (len(set(a) - set(b)), len(set(b) - set(a))))
for k in list(set(b) - set(a))[:8]:
    print("   bg_test only:", k[:40], sorted(b[k]))
