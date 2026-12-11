# -*- coding: utf-8 -*-
"""按 NUL 切记录，对比两处场景的完整记录序列（含语音 id / 立绘记录），
看第二处缺文本的那个位置是不是"只剩语音 id 的记录"。"""
import io, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
SPT = os.path.join(HERE, "..", "..", "spt", "0102.spt")
buf = bytes(b ^ 0xFF for b in open(SPT, "rb").read())


def records(lo, hi):
    """在 [lo,hi) 内按 NUL 切，返回 (绝对偏移, 原始字节, 解码文本)。"""
    out = []
    i = lo
    while i < hi:
        j = buf.find(b"\x00", i)
        if j < 0 or j >= hi:
            j = hi
        out.append((i, buf[i:j], buf[i:j].decode("cp932", errors="replace")))
        i = j + 1
    return out


def show(tag, lo, hi):
    print("\n========== %s [%d..%d) ==========" % (tag, lo, hi))
    for off, raw, txt in records(lo, hi):
        t = txt.replace("\r\n", "⏎")
        pre = raw[:1]
        print("%7d  %-34s | %s" % (off, " ".join("%02X" % c for c in raw[:4]), t[:70]))


show("第一处场景", 627500, 627900)
show("第二处场景", 726150, 726520)
