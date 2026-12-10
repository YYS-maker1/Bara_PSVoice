# -*- coding: utf-8 -*-
"""build_recvoice_units.py —— 用问卷答案直接写 JPVoice.recvoice。

前提：JPVoice.recs 由 build_recs_units.py 生成，条号 = 问卷 pc_no - 1。

规则：
  · 这一行填了语音 → (章, 行号-1) → 语音ID
  · 这一行是台词/心理但**留空** → (章, 行号-1) → "-"（认得出、但按问卷不播）
    运行时 DLL 把 "-" 当作"确定不放"，就不会再退回文本匹配乱配。
  · 旁白行不进表（本来就不该有语音）。
  · 序章伪章（1000/1001）沿用旧 recvoice 的条目。

用法：python _analysis/build_recvoice_units.py [答案目录]
"""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = qb.ROOT
OUT = os.path.join(ROOT, "JPVoice.recvoice")
CHS = ["0102", "0103", "0104", "0105", "0106", "0107",
       "0304", "0305", "0306", "0307", "0405", "0406", "0407",
       "0506", "0507", "0607"]


def main():
    ansdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_scene5_answer")
    rows = []
    nfill = nblank = 0
    for ch in CHS:
        p = os.path.join(ansdir, "scene5_%s.tsv" % ch)
        if not os.path.exists(p):
            print("!! 缺 %s" % p)
            continue
        chno = int(ch)
        with open(p, encoding="utf-8", errors="replace") as fh:
            fh.readline()
            for line in fh:
                c = line.rstrip("\n").split("\t")
                if len(c) < 11:
                    continue
                pc_no = int(c[3])
                num, vid = c[5].strip(), c[7].strip()
                if num and vid:
                    rows.append((chno, pc_no - 1, vid))
                    nfill += 1
                elif not num:
                    rows.append((chno, pc_no - 1, "-"))
                    nblank += 1
    # 序章（伪章 1000）：答案在 scene5_op.tsv，行号 = pc_no - 1（和 recs 一致）。
    # 问卷里没有输入框的那些行（PC 原生就有语音）也要写 "-"：认得出、但不补音，
    # 免得退回文本匹配去配到别的章同一句上。
    pop = os.path.join(ansdir, "scene5_op.tsv")
    nop = 0
    if os.path.exists(pop):
        import quiz_op_build as ob
        _units, _data, natives = ob.op_native_set()
        seen = set()
        with open(pop, encoding="utf-8", errors="replace") as fh:
            fh.readline()
            for line in fh:
                c = line.rstrip("\n").split("\t")
                if len(c) < 11:
                    continue
                pc_no = int(c[3])
                num, vid = c[5].strip(), c[7].strip()
                seen.add(pc_no - 1)
                if num and vid:
                    rows.append((1000, pc_no - 1, vid))
                    nfill += 1
                else:
                    rows.append((1000, pc_no - 1, "-"))
                    nblank += 1
                nop += 1
        for no in sorted(natives):
            if no not in seen:
                rows.append((1000, no, "-"))
                nblank += 1
                nop += 1
        print("序章：问卷 %d 行 + PC 原生 %d 行" % (len(seen), len(natives)))
    # ROSE_backscript（伪章 1001）沿用旧表
    old = os.path.join(ROOT, "JPVoice.recvoice")
    kept = 0
    if os.path.exists(old):
        for line in open(old, encoding="utf-8"):
            if line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) >= 3 and c[0] == "1001":
                rows.append((int(c[0]), int(c[1]), c[2]))
                kept += 1
    rows.sort()
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("# JPVoice.recvoice —— 章<TAB>条号<TAB>语音ID"
                "（由 build_recvoice_units.py 生成；\"-\" = 按问卷这行不播）\n")
        for ch, no, vid in rows:
            f.write("%d\t%d\t%s\n" % (ch, no, vid))
    print("填了语音 %d 行，留空（标记不播）%d 行，序章沿用 %d 行" % (nfill, nblank, kept))
    print("写出 %s（%d 行）" % (OUT, len(rows)))


if __name__ == "__main__":
    main()
