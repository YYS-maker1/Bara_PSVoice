"""_ins_dbg.py — 看 difflib 把"先生……？"这一行归到哪种 opcode。

用法：
    py _analysis\\re\\_ins_dbg.py 0102 先生
"""
import difflib
import sys

sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import quiz_build as qb          # noqa: E402
import quiz6_build as q6         # noqa: E402

qb.spt_records = q6.spt_records_v3
tab = qb.ps_records()
names = qb.ps_speakers(tab)

ch = sys.argv[1] if len(sys.argv) > 1 else "0102"
needle = sys.argv[2] if len(sys.argv) > 2 else "先生"
units = q6.chapter_units(ch, names)
pc_keys = [u["key"] for u in units]
ps = sorted((rec, vid, text) for rec, vid, text in tab.get(ch, []))
ps_keys = [qb.norm(qb.ps_info(t)[1]) for rec, v, t in ps]

targets = [j for j, k in enumerate(ps_keys) if needle in ps[j][2]]
print("PS 里含「%s」的行：%d 个" % (needle, len(targets)))
sm = difflib.SequenceMatcher(None, pc_keys, ps_keys, autojunk=False)
ops = sm.get_opcodes()
for j in targets:
    for tag, i1, i2, j1, j2 in ops:
        if j1 <= j < j2:
            print("  PS j=%d rec=%d %r  → opcode %s pc[%d:%d] ps[%d:%d]"
                  % (j, ps[j][0], ps[j][2][:24], tag, i1, i2, j1, j2))
            print("     PC 这段：", [pc_keys[i][:14] for i in range(i1, min(i2, i1 + 4))])
            break
