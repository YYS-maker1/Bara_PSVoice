# -*- coding: utf-8 -*-
"""给 JPVoice.ini 加 blopen=0（打开履历不自动播），按字节保原编码写回。"""
import sys

P = r"D:\Cyc Rose\Bara_re\JPVoice.ini"
NL = "\r\r\n"
s = open(P, encoding="utf-8", newline="").read()

if "blopen=" not in s:
    add = NL.join([
        "; 1 = 打开履历的那一刻就把最下面（最新）那句再播一遍（默认 0：不播）",
        "blopen=0",
        "",
    ])
    s = s.replace("blbtn=1" + NL, "blbtn=1" + NL + add, 1)
    open(P, "w", encoding="utf-8", newline="").write(s)

t = open(P, encoding="utf-8", newline="").read()
i = t.find("blplay=")
sys.stdout.buffer.write(t[i - 60:i + 420].replace(NL, "\n").encode("utf-8"))
