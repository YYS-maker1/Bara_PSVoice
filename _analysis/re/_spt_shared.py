# -*- coding: utf-8 -*-
"""验证「先生……？」是不是"编译器去重、第二处只引用"。

做法：在 0102.spt（XOR 0xFF 后）里找这句的字面量字节，
      再看第二处场景（2334/2336 之间）那一带的原始记录长什么样。
"""
import io, os, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
SPT = os.path.join(HERE, "..", "..", "spt", "0102.spt")

raw = open(SPT, "rb").read()
print("文件大小", len(raw))
buf = bytes(b ^ 0xFF for b in raw)

NEEDLES = [
    "「先生……？」",
    "「君のような聡い人が気付かず",
    "「彼にあそこまでさせたのは、要君、君ですよ」",
    "「まったく、おかしなことですねえ」",
]


def find_all(b, sub):
    out, i = [], b.find(sub)
    while i >= 0:
        out.append(i)
        i = b.find(sub, i + 1)
    return out


print("\n=== 字面量出现次数 ===")
for s in NEEDLES:
    b = s.encode("cp932")
    hits = find_all(buf, b)
    print("%-42s len=%-4d 出现 %d 次 @ %s" % (s, len(b), len(hits), hits))

# 第二处场景：定位「彼にあそこまでさせたのは」前面的字节
key = "「彼にあそこまでさせたのは、要君、君ですよ」".encode("cp932")
h = find_all(buf, key)
print("\n=== 第二处场景前后原始字节 ===")
for off in h:
    lo = max(0, off - 260)
    seg = buf[lo:off]
    print("\n--- 命中 @%d ，前 260 字节 dump ---" % off)
    for r in range(0, len(seg), 16):
        line = seg[r:r + 16]
        hexs = " ".join("%02X" % c for c in line)
        txt = "".join(chr(c) if 32 <= c < 127 else ("·" if c >= 0x80 else ".") for c in line)
        print("%06X  %-47s  %s" % (lo + r, hexs, txt))
    print("  → 命中处起 80 字节：")
    tail = buf[off:off + 80]
    print("  ", tail.decode("cp932", errors="replace").replace("\x00", "«"))

# 文本区是否连续：看 1334 号那一份周围
print("\n=== 「先生……？」所在的原始上下文（前 200 / 后 120 字节）===")
b = "「先生……？」".encode("cp932")
for off in find_all(buf, b):
    lo, hi = max(0, off - 200), min(len(buf), off + len(b) + 120)
    seg = buf[lo:hi]
    print("\n--- @%d ---" % off)
    print(seg.decode("cp932", errors="replace").replace("\x00", "«"))
