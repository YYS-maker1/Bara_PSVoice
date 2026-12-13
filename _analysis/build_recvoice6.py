# -*- coding: utf-8 -*-
"""build_recvoice6.py —— 用 quiz6 的答案直接写 JPVoice.recvoice。

前提：JPVoice.recs 由 build_recs6.py 生成，条号 = quiz6 问卷 pc_no - 1。

规则（和上一轮一致）：
  · 这一行填了语音 → (章, 行号-1) → 语音ID
  · 这一行是台词/心理但**留空** → (章, 行号-1) → "-"（认得出、但按问卷不播）
    运行时 DLL 把 "-" 当作"确定不放"，就不会退回文本匹配乱配。
  · 旁白行不在答案里（导出只导 mapped 行），本来就不该有语音。
  · 序章（1000）：读 `_answer/quiz6/scene6_op.tsv`（2026-12-13 起参与；以前是"沿用旧表"，
    但旧 op 页的行号和现在的解析器差几行，条号必须跟着换）。
  · ROSE_backscript（1001）：沿用旧 recvoice 的条目。

用法：python _analysis/build_recvoice6.py [答案目录]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(ROOT, "JPVoice.recvoice")
CHS = ["0102", "0103", "0104", "0105", "0106", "0107",
       "0304", "0305", "0306", "0307", "0405", "0406", "0407",
       "0506", "0507", "0607"]
KEEP = (1001,)


def main():
    ansdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_answer", "quiz6")
    rows = []
    nfill = nblank = 0

    def add(label, fname, chno):
        """读一份导出的答案，按 (章, 行号-1) 记进 rows。"""
        nonlocal nfill, nblank
        p = os.path.join(ansdir, fname)
        if not os.path.exists(p):
            print("!! 缺 %s" % p)
            return
        nf = nb = 0
        with open(p, encoding="utf-8", errors="replace") as fh:
            fh.readline()
            for line in fh:
                c = line.rstrip("\n").split("\t")
                if len(c) < 11 or not c[3].isdigit():
                    continue
                pc_no = int(c[3])
                num, vid = c[5].strip(), c[7].strip()
                if num and vid:
                    rows.append((chno, pc_no - 1, vid))
                    nf += 1
                elif not num:
                    rows.append((chno, pc_no - 1, "-"))
                    nb += 1
                else:                      # 填了号但没 vid（不应该出现）
                    print("  !! %s 行%d 填了 %s 却没有 ps_vid" % (label, pc_no, num))
        nfill += nf
        nblank += nb
        print("%s  填语音 %5d 行，留空(记 -) %5d 行" % (label, nf, nb))

    for ch in CHS:
        add(ch, "scene6_%s.tsv" % ch, int(ch))
    # 序章：伪章 1000（行号 = op.html 的 pc_no - 1）
    add("op", "scene6_op.tsv", 1000)
    # 1001 沿用旧表
    old = os.path.join(ROOT, "JPVoice.recvoice")
    kept = 0
    if os.path.exists(old):
        for line in open(old, encoding="utf-8"):
            if line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) >= 3 and c[0].isdigit() and int(c[0]) in KEEP:
                rows.append((int(c[0]), int(c[1]), c[2]))
                kept += 1
    rows.sort()
    seen = {}
    for ch, no, vid in rows:
        if (ch, no) in seen:
            print("  !! 重复键 (%d,%d)：%s / %s" % (ch, no, seen[(ch, no)], vid))
        seen[(ch, no)] = vid
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("# JPVoice.recvoice —— 章<TAB>条号<TAB>语音ID"
                "（由 build_recvoice6.py 生成；\"-\" = 按问卷这行不播）\n")
        for ch, no, vid in rows:
            f.write("%d\t%d\t%s\n" % (ch, no, vid))
    print("填了语音 %d 行，留空（标记不播）%d 行，1001 沿用 %d 行"
          % (nfill, nblank, kept))
    print("写出 %s（%d 行）" % (OUT, len(rows)))


if __name__ == "__main__":
    main()
