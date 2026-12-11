# -*- coding: utf-8 -*-
"""精确测量 _fix_junk 的效果：把它换成"原样返回"，对比行数与差异（逐章）。"""
import collections, io, os, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, AN)
import quiz_build as qb
import quiz6_build as q6

tab = qb.ps_records()
names = qb.ps_speakers(tab)
q6.qb.spt_records = q6.spt_records_v3
real = q6._fix_junk
total = 0
CHS = ["0102", "0103", "0104", "0105", "0106", "0107", "0304", "0305", "0306",
       "0307", "0405", "0406", "0407", "0506", "0507", "0607"]
for ch in CHS:
    q6._fix_junk = real
    new = [u["text"] for u in q6.chapter_units(ch, names)]
    q6._fix_junk = lambda s, nm: s
    old = [u["text"] for u in q6.chapter_units(ch, names)]
    q6._fix_junk = real
    sn = collections.Counter(qb.norm(t) for t in new)
    so = collections.Counter(qb.norm(t) for t in old)
    add = sn - so
    rem = so - sn
    total += sum(add.values())
    print("%s  %4d → %4d  (+%d)   新增正文 %d 条 / 消失 %d 条"
          % (ch, len(old), len(new), len(new) - len(old), sum(add.values()), sum(rem.values())))
    for k, c in list(rem.items())[:3]:
        print("       - %s" % k[:60])
    dupk = [k for k in add if so.get(k)]
    if dupk:
        print("       ! 其中有 %d 条是「原本已有同一句的重复份」：" % len(dupk))
        for k in dupk[:6]:
            print("           · %s" % k[:60])
print("\n合计新增 %d 条" % total)
