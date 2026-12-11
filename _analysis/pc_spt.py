"""pc_spt.py — 试解 PC 的 spt\*.spt（疑似 LZSS）。

信号：解出来应该能看到 cp932 日文，或者 .vmc 的结构（首 u32 = 字数）。
"""
import sys, os, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
D = r"D:\Cyc Rose\Bara_re\spt"


def jp_ratio(b):
    # cp932 双字节占比
    c = i = 0
    while i < len(b) - 1:
        x = b[i]
        if 0x81 <= x <= 0x9F or 0xE0 <= x <= 0xEF:
            c += 1
            i += 2
        else:
            i += 1
    return c / max(len(b) // 2, 1)


def lzss(data, flags_msb=True, lit_high=True, off_bits=12, len_bits=4, init=0x20,
         min_len=3):
    out = bytearray(init.to_bytes(1, "little") * 1)
    ring = bytearray([init]) * (1 << off_bits)
    r = 0
    bit = 0
    flag = 0
    i = 0
    n = len(data)
    while i < n:
        if bit == 0:
            flag = data[i]
            i += 1
            bit = 8
        taken = (flag & 0x80) if flags_msb else (flag & 1)
        if not flags_msb:
            flag >>= 1
        else:
            flag = (flag << 1) & 0xFF
        bit -= 1
        is_lit = bool(taken) if lit_high else not bool(taken)
        if is_lit:
            if i >= n:
                break
            c = data[i]
            i += 1
            out.append(c)
            ring[r] = c
            r = (r + 1) & ((1 << off_bits) - 1)
        else:
            if i + 1 >= n:
                break
            b1 = data[i]
            b2 = data[i + 1]
            i += 2
            if off_bits == 12:
                off = b1 | ((b2 & 0xF0) << 4)
                ln = (b2 & 0x0F) + min_len
            else:
                off = b1 | ((b2 & 0xF8) << 5)
                ln = (b2 & 0x07) + min_len
            for k in range(ln):
                c = ring[(off + k) & ((1 << off_bits) - 1)]
                out.append(c)
                ring[r] = c
                r = (r + 1) & ((1 << off_bits) - 1)
    return bytes(out)


files = sorted(f for f in os.listdir(D) if f.endswith(".spt"))
src = os.path.join(D, "0106.spt")
b = open(src, "rb").read()
print("试解 %s (%d 字节)" % (src, len(b)))
best = None
for msb in (True, False):
    for lit_high in (True, False):
        try:
            out = lzss(b, flags_msb=msb, lit_high=lit_high)
        except Exception as e:
            continue
        r = jp_ratio(out)
        head = out[:16].hex(" ")
        print("  msb=%s lit_high=%s -> %7d 字节  日文占比 %.2f  头 %s" %
              (msb, lit_high, len(out), r, head))
        if best is None or r > best[0]:
            best = (r, msb, lit_high, out)
print("\n最好: 日文占比 %.2f (msb=%s lit_high=%s)" % (best[0], best[1], best[2]))
open(os.path.join(r"D:\Cyc Rose\Bara_re\_analysis", "spt_try.bin"), "wb").write(best[3])
print("样例文本:", best[3][:400].decode("cp932", "replace")[:160])
