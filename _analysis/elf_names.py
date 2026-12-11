import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV, LS = 0x1000, 0x100000, 0x188280
def va2off(va):
    return LO + (va - LV) if LV <= va < LV + LS else None
def u32(va):
    o = va2off(va)
    return struct.unpack("<I", B[o:o+4])[0] if o is not None else None
def cstr(va, n=24):
    o = va2off(va)
    if o is None:
        return None
    e = o
    while e < len(B) and B[e] != 0 and e - o < n:
        e += 1
    raw = B[o:e]
    for enc in ("ascii", "cp932"):
        try:
            s = raw.decode(enc)
            if all(32 <= ord(c) < 127 for c in s):
                return s
        except Exception:
            pass
    try:
        return B[o:e].decode("cp932", "replace")
    except Exception:
        return None

base = 0x1B9638
print("=== 0x1B9638 指针数组前 30 项 ===")
for i in range(30):
    p = u32(base + i * 4)
    if p is None:
        break
    s = cstr(p) if (LV <= p < LV + LS) else f"<非VA {p:#x}>"
    print(f"  [{i:2d}] ptr={p:#010x} {s!r}")
# 顺便看前后区域是不是还有别的表
for b2 in (0x1B9600, 0x1B9700):
    print(f"--- {b2:#x} 附近 6 项 ---")
    for i in range(6):
        p = u32(b2 + i*4)
        s = cstr(p) if (p and LV <= p < LV + LS) else None
        print(f"   {b2+i*4:#x}: {p:#010x} {s!r}" if p else f"   {b2+i*4:#x}: None")
