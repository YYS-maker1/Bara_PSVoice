# -*- coding: utf-8 -*-
"""修掉文档里被 PowerShell 吃掉反引号留下的 0x08（退格）字符：
把 `\\x08lopen` 还原成 `` `blopen ``，并顺手把 §1 那句"刚打开就播"改成"刚打开不播"。"""
import sys

P = r"D:\Cyc Rose\Bara_re\_analysis\履历回放.md"
s = open(P, encoding="utf-8", newline="").read()

s = s.replace("\x08lopen", "`blopen")
s = s.replace("\x08", "")

old = "刚打开履历时播最下面（最新）那一句；已经在前面的剧情里播过的那条不重播。"
new = ("刚打开履历**不播**（`blopen=0`：往上滚只是想看一眼，不该再响一遍刚才那句）；\n"
       "之后**滚一格播刚滚出来的那一句**；想听指定哪句就点行首那个 ♪。")
if old in s:
    s = s.replace(old, new, 1)

open(P, "w", encoding="utf-8", newline="").write(s)

t = open(P, encoding="utf-8").read()
print("backspace left:", t.count("\x08"))
print("blopen count:", t.count("blopen"))
i = t.find("## 4.2")
sys.stdout.buffer.write(t[i:i + 420].encode("utf-8"))
