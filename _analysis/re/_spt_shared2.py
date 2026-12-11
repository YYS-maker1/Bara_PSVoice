# -*- coding: utf-8 -*-
"""对照两处场景的原始字节，看第二处是"引用"还是"干脆没有"。"""
import io, os, re, struct, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
SPT = os.path.join(HERE, "..", "..", "spt", "0102.spt")
buf = bytes(b ^ 0xFF for b in open(SPT, "rb").read())


def dump(lo, hi, tag):
    print("\n===== %s  [%d..%d) =====" % (tag, lo, hi))
    seg = buf[lo:hi]
    for r in range(0, len(seg), 16):
        line = seg[r:r + 16]
        hexs = " ".join("%02X" % c for c in line)
        txt = "".join(chr(c) if 32 <= c < 127 else "." for c in line)
        print("%06X  %-47s  %s" % (lo + r, hexs, txt))
    print("--- cp932 ---")
    print(seg.decode("cp932", errors="replace").replace("\x00", "«"))


# 第一处（完整，含「先生……？」）
dump(627560, 627800, "第一处场景")
# 第二处（同一段对白，缺「先生……？」）
dump(726220, 726400, "第二处场景")

# 有没有指回 627736 的指针？
print("\n=== 全文件搜 4 字节 LE 指针 ===")
for target in (627736, 627736 - 0, 0x993E8):
    pat = struct.pack("<I", target)
    hits = [i for i in range(len(buf) - 3) if buf[i:i + 4] == pat]
    print("  指向 %d (0x%X) 的 dword 出现 %d 次 @ %s" % (target, target, len(hits), hits[:10]))

# 第二处缺口的字节点一下（看是不是"空记录"占位）
print("\n=== 第二处缺口的字节（726334..726396）===")
seg = buf[726334:726396]
print(" ".join("%02X" % c for c in seg), "  len=", len(seg))
print(repr(seg))
