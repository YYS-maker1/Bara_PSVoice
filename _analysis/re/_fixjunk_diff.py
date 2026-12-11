# -*- coding: utf-8 -*-
"""_fix_junk 到底多捞回来哪些行？逐条对比（前/后）好目检有没有捞垃圾。"""
import io, os, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, AN)
import quiz_build as qb
import quiz6_build as q6

CH = sys.argv[1] if len(sys.argv) > 1 else "0104"
tab = qb.ps_records()
names = qb.ps_speakers(tab)

q6.qb.spt_records = q6.spt_records_v3
new = q6.chapter_units(CH, names)

qb.spt_records = q6._STRICT
old = qb.pc_units(CH, names)
qb.spt_records = q6.spt_records_v3

ot = [u["text"] for u in old]
nt = [u["text"] for u in new]
print("旧 %d 行 / 新 %d 行" % (len(ot), len(nt)))
so = set(qb.norm(t) for t in ot)
sn = set(qb.norm(t) for t in nt)
add = [t for t in nt if qb.norm(t) not in so]
print("\n按归一化正文算，真正新增 %d 条：" % len(add))
for t in add[:60]:
    print("   + %s" % t.replace("\n", "⏎")[:70])
print("\n整体丢了 %d 条（旧有新无）：" % len([t for t in ot if qb.norm(t) not in sn]))
for t in [t for t in ot if qb.norm(t) not in sn][:40]:
    print("   - %s" % t.replace("\n", "⏎")[:70])
