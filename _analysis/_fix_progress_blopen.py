# -*- coding: utf-8 -*-
"""PROGRESS.md：把"刚打开 = 最下面（最新）"那条规则改成"刚打开不播（blopen=0）"。"""
import sys

P = r"D:\Cyc Rose\Bara_re\PROGRESS.md"
s = open(P, encoding="utf-8", newline="").read()

old = "3. 按**位置**挑要播的那条：刚打开 = 最下面（最新）；往上翻 = 顶上刚露出来的；\n   往下翻 = 底下刚露出来的；页面没变就不播；"
new = ("3. 按**位置**挑要播的那条：**刚打开不播**（`blopen=0`；实测打开就播太吵）、\n"
       "   往上翻 = 顶上刚露出来的、往下翻 = 底下刚露出来的；页面没变就不播；")
if old not in s:
    raise SystemExit("没找到要替换的那三行")
s = s.replace(old, new, 1)
open(P, "w", encoding="utf-8", newline="").write(s)
print("PROGRESS updated")
