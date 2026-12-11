# -*- coding: utf-8 -*-
"""build_recs_units.py —— 用**问卷的行序列**重建 JPVoice.recs。

为什么重做：原来的 build_recs 用另一套（更严的）spt 解析，条号是它自己数的，
和问卷里的 pc_no 没有对应关系。于是 recvoice 只能靠"文本 → 条号"猜，
同一句出现多次时不是漏就是配错（0103 的「なに？」、0104 的「はい」都是这么错的）。

现在让两边**共用同一份解析**（quiz5_build.chapter_units）：
  recs 的条号 = 问卷的 pc_no - 1（同一章内）
这样 recvoice 可以直接写成 (章, 行号-1) → 语音，包含"这行留空 = 不放"的结论，
运行时按条号查表就是问卷的结论，不再需要猜。

输出仍是 JPVoice.recs 的老格式： 章<TAB>条号<TAB>归一化文本（一条记录可多行变体）

用法：python _analysis/build_recs_units.py [输出路径]
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb
import quiz5_build as q5

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = qb.ROOT
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "JPVoice.recs")

DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
CUT = re.compile(r"[\u23ce\u21b5]")
CHS = ["0102", "0103", "0104", "0105", "0106", "0107",
       "0304", "0305", "0306", "0307", "0405", "0406", "0407",
       "0506", "0507", "0607"]


def norm(s):
    s = CUT.sub("", s or "")
    return "".join(c for c in s if c not in DROP)


def variants(u):
    """一条记录给几个"可匹配的键"：整段、从「起的正文、说话人+正文。"""
    t = (u["text"] or "").replace("\n", "\n")
    out = []
    for cand in (t, t[t.find("「"):] if "「" in t else t,
                 (u["speaker"] + t) if u["speaker"] else t):
        k = norm(cand)
        if len(k) >= 2 and k not in out:
            out.append(k)
    return out


def main():
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    del tab
    qb.spt_records = q5.spt_records_relaxed
    lines = ["# JPVoice.recs —— 章<TAB>条号<TAB>归一化文本（由 build_recs_units.py 生成："
             "条号 = 问卷 pc_no - 1）"]
    tot = 0
    for ch in CHS:
        units = q5.chapter_units(ch, names)
        chno = int(ch)
        for u in units:
            for k in variants(u):
                lines.append("%d\t%d\t%s" % (chno, u["no"], k))
                tot += 1
        print("%s  %d 条记录 / %d 个键" % (ch, len(units), tot))
    # 序章（op.spt）现在也有自己的问卷了：条号和 quiz_op 的行号一致（pc_no - 1），
    # 用同一个解析器重建，替换掉旧 recs 里那套编号。
    units = q5.chapter_units("op", names)
    for u in units:
        for k in variants(u):
            lines.append("%d\t%d\t%s" % (1000, u["no"], k))
            tot += 1
    print("op  %d 条记录 / %d 个键" % (len(units), tot))
    # ROSE_backscript（伪章 1001）没有问卷，仍沿用旧 recs 的那一份。
    old = os.path.join(ROOT, "JPVoice.recs")
    kept = 0
    if os.path.exists(old):
        for line in open(old, encoding="utf-8"):
            if line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) >= 3 and c[0] == "1001":
                lines.append(line.rstrip("\n"))
                kept += 1
    print("沿用旧 recs 的 ROSE_backscript 行：%d" % kept)
    open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("写出 %s（%d 行）" % (OUT, len(lines) - 1))


if __name__ == "__main__":
    main()
