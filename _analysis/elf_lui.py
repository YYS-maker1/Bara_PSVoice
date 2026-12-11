import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90"
B = open(P, "rb").read()
LOAD_OFF, LOAD_VA, LOAD_SZ = 0x1000, 0x100000, 0x188280

def va2off(va):
    if LOAD_VA <= va < LOAD_VA + LOAD_SZ:
        return LOAD_OFF + (va - LOAD_VA)
    return None

def find_hi_lo(va):
    """返回引用该 VA 的 lui/addiu 或 lui/ori 指令对的文件偏移列表"""
    hi = (va + 0x8000) >> 16
    lo = va & 0xFFFF
    hits = []
    n = LOAD_SZ // 4
    for i in range(n - 4):
        o = LOAD_OFF + i * 4
        w = struct.unpack("<I", B[o:o+4])[0]
        if (w >> 26) != 0x0F:            # lui
            continue
        if (w & 0xFFFF) != hi:
            continue
        rt = (w >> 16) & 0x1F
        for k in range(1, 5):
            o2 = o + k * 4
            w2 = struct.unpack("<I", B[o2:o2+4])[0]
            op2 = w2 >> 26
            if op2 not in (0x09, 0x0D):  # addiu / ori
                continue
            if ((w2 >> 16) & 0x1F) != rt:
                continue
            imm = w2 & 0xFFFF
            if (op2 == 0x0D and imm == lo) or (op2 == 0x09 and (imm if imm < 0x8000 else imm - 0x10000) == (lo if lo < 0x8000 else lo - 0x10000)):
                hits.append((o, o2, k))
    return hits

for name, va in (("vmc\\sys.vmc", 0x2275A0), ("vmc\\op.vmc", 0x2275B0),
                 (".lst", 0x287E70), (".vtb", 0x22D2B8), ("afs01", 0x22DED0)):
    h = find_hi_lo(va)
    print(f"{name:<14} VA {va:#x}: {len(h)} 处")
    for o, o2, k in h[:8]:
        va_code = LOAD_VA + (o - LOAD_OFF)
        print(f"    lui @{va_code:#010x} (file {o:#x}), +{k} 指令完成拼址")
