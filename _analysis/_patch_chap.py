# -*- coding: utf-8 -*-
"""_patch_chap.py — 打开新 spt 时，把"上一句认出来的章"也切到新章。"""
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()
old = """    g_curFile = chapter;
    g_curRec = -1;
    ClearLastRec(chapter);"""
new = """    g_curFile = chapter;
    g_curRec = -1;
    ClearLastRec(chapter);
    /* 换脚本 = 换章：「上一句认出来的章」也要跟着换。否则刚进新场景时还会
       先拿上一章去认 —— 序章伪章 1000 里的「…………」和正文里的一模一样，
       不切的话正文那句会被配到序章的那条录音上。 */
    g_recLastChap = chapter;"""
print("count", s.count(old))
s = s.replace(old, new)
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")
