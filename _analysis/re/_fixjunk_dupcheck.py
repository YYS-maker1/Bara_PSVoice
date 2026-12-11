# -*- coding: utf-8 -*-
"""抽查：被标成"重复份"的几句，在 spt 池里到底有几份（2 份 = 真重复，脚本两次说到）。"""
import io, os, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

CASES = [
    ("0104", "その上、君はそいつの顔を知らないわけだ"),
    ("0104", "ネタになりそうだなあ"),
    ("0405", "じゃあ、どうしてこんな真似を"),
    ("0406", "他の人例えば、金子君と言ったか"),
    ("0102", "…………！！"),
]
for ch, needle in CASES:
    b = bytes(v ^ 0xFF for v in open(os.path.join(ROOT, "spt", ch + ".spt"), "rb").read())
    recs, i = [], 0
    while i < len(b):
        j = b.find(b"\x00", i)
        if j < 0:
            j = len(b)
        recs.append(b[i:j].decode("cp932", "replace"))
        i = j + 1
    hits = [k for k, r in enumerate(recs) if needle in r]
    print("%s 「%s」→ 池里 %d 份 %s" % (ch, needle, len(hits), hits[:6]))
