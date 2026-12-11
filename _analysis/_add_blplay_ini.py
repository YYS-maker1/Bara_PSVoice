# -*- coding: utf-8 -*-
"""把 blplay=1 那一段插进 JPVoice.ini（按字节保原编码写回，不碰行尾/注释）"""
import io
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
P = ROOT + r"\JPVoice.ini"
MARK = "; ---------- 履历（backlog）探针 ----------"
NL = "\r\r\n"

s = open(P, encoding="utf-8", newline="").read()
if "blplay=" in s:
    print("already has blplay")
    sys.exit(0)
i = s.index(MARK)
add = NL.join([
    "; ---------- 履历（追憶）界面里回放补丁语音 ----------",
    "; 1 = 打开：履历界面里滚轮每翻一行，播刚滚出来的那一句（补丁语音）",
    ";     刚打开履历时播最下面（最新）那一句；刚在剧情里播过的那条不重播。",
    ";     履历是每 47ms 整屏重画一次，识别靠 RecProbe 的突发检测，规则见",
    ";     _analysis\\履历回放.md。设成 0 就退回履历里完全没有声音。",
    "blplay=1",
    "",
    "",
])
s2 = s[:i] + add + s[i:]
open(P, "w", encoding="utf-8", newline="").write(s2)
print("inserted, len", len(s2))

t = open(P, encoding="utf-8", newline="").read()
j = t.find("履历（追憶）界面里回放")
sys.stdout.buffer.write(t[j - 90:j + 460].replace("\r\r\n", "\n").encode("utf-8"))
