# -*- coding: utf-8 -*-
"""build_recs6.py —— 用 **quiz6 问卷页面的行序列**重建 JPVoice.recs。

为什么从 HTML 里取，而不是重新解析 spt：
  recs 的条号必须等于问卷的 `pc_no - 1`，而问卷的行序列 = 解析结果 **+ 补回的
  共享字面量行（insert_shared_lines 插进去的那 14 行）**。页面里的 DATA.pc 就是最终序列，
  直接用它，条号天然对齐，不会因为再解析一次而差一行。

  · 16 章：逐章读 `_analysis/quiz6/<章>.html` 的 DATA.pc；
  · 序章（伪章 1000）：读 `_analysis/quiz6/op.html` 的 DATA.pc（2026-12-13 补上；
    以前是"沿用旧 recs"，但旧 op 页的行序和现在的解析器差 6 行，条号必须一起换）；
  · ROSE_backscript（1001）：问卷没这一页，从旧 recs 原样沿用。

输出格式同旧版： 章<TAB>条号<TAB>归一化文本（一条记录可以有多个变体）

用法：python _analysis/build_recs6.py [输出路径]
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
QUIZ = os.path.join(HERE, "quiz6")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "JPVoice.recs")

DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
CUT = re.compile(r"[\u23ce\u21b5]")
CHS = ["0102", "0103", "0104", "0105", "0106", "0107",
       "0304", "0305", "0306", "0307", "0405", "0406", "0407",
       "0506", "0507", "0607"]
KEEP = (1001,)          # ROSE_backscript：问卷没这页，沿用旧 recs


def norm(s):
    s = CUT.sub("", s or "")
    return "".join(c for c in s if c not in DROP)


def variants(text, spk):
    """一条记录给几个"可匹配的键"：整段、从「起的正文、说话人+正文。"""
    out = []
    for cand in (text, text[text.find("「"):] if "「" in text else text,
                 (spk + text) if spk else text):
        k = norm(cand)
        if len(k) >= 2 and k not in out:
            out.append(k)
    return out


def load_page(ch):
    h = io.open(os.path.join(QUIZ, ch + ".html"), encoding="utf-8").read()
    return json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))


def main():
    lines = ["# JPVoice.recs —— 章<TAB>条号<TAB>归一化文本"
             "（由 build_recs6.py 生成：条号 = quiz6 问卷 pc_no - 1）"]
    tot_keys = 0
    tot_rows = 0
    for ch in CHS:
        d = load_page(ch)
        rows = d["pc"]
        nk = 0
        for i, p in enumerate(rows):
            for k in variants(p["text"], p.get("spk")):
                lines.append("%d\t%d\t%s" % (int(ch), i, k))
                nk += 1
        tot_keys += nk
        tot_rows += len(rows)
        print("%s  %5d 行 → %6d 个键" % (ch, len(rows), nk))
    # 序章：伪章 1000，行序 = quiz6/op.html 的 DATA.pc（条号 = pc_no - 1）
    d = load_page("op")
    rows = d["pc"]
    nk = 0
    for i, p in enumerate(rows):
        for k in variants(p["text"], p.get("spk")):
            lines.append("%d\t%d\t%s" % (1000, i, k))
            nk += 1
    tot_keys += nk
    tot_rows += len(rows)
    print("op  %5d 行 → %6d 个键（伪章 1000）" % (len(rows), nk))
    # ROSE_backscript（1001）：沿用旧 recs
    old = os.path.join(ROOT, "JPVoice.recs")
    kept = 0
    if os.path.exists(old):
        for line in io.open(old, encoding="utf-8"):
            if line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) >= 3 and c[0].isdigit() and int(c[0]) in KEEP:
                lines.append(line.rstrip("\n"))
                kept += 1
    print("沿用旧 recs（1001）：%d 行" % kept)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("写出 %s：%d 行（16 章 %d 行 %d 个键 + 沿用 %d）"
          % (OUT, len(lines) - 1, tot_rows, tot_keys, kept))


if __name__ == "__main__":
    main()
