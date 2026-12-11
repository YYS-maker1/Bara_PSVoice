# -*- coding: utf-8 -*-
"""往 JPVoice.ini 加 blbtn=1（♪ 按钮），并把 glyphs 关回 0。按字节保原编码写回。"""
import sys

P = r"D:\Cyc Rose\Bara_re\JPVoice.ini"
NL = "\r\r\n"
s = open(P, encoding="utf-8", newline="").read()

if "blbtn=" not in s:
    add = NL.join([
        "; 1 = 履历里给「我们补过音」的行画一个 ♪，点它就重放这一句",
        "blbtn=1",
        "",
    ])
    s = s.replace("blplay=1" + NL, "blplay=1" + NL + add, 1)

if "glyphs=6" in s:
    s = s.replace("glyphs=6", "glyphs=0")

open(P, "w", encoding="utf-8", newline="").write(s)

t = open(P, encoding="utf-8", newline="").read()
i = t.find("blplay=")
sys.stdout.buffer.write(t[i - 200:i + 260].replace(NL, "\n").encode("utf-8"))
print("\nglyphs:", [l.strip() for l in t.split(NL) if l.strip().startswith("glyphs=")])
