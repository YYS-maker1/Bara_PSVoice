import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV, LS = 0x1000, 0x100000, 0x188280
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True; md.skipdata = True
ins = list(md.disasm(B[LO:LO+LS], LV))
def disp(x):
    try:
        if x.id == 0 or not x.operands:
            return None
        for op in x.operands:
            if op.type == 3:
                return op.mem.disp
    except Exception:
        return None
    return None
a130 = [(i, x.address) for i, x in enumerate(ins) if disp(x) == 0x130]
a134 = [(i, x.address) for i, x in enumerate(ins) if disp(x) == 0x134]
print("0x130 引用", len(a130), " 0x134 引用", len(a134))
pairs = []
for i, a in a130:
    for j, b in a134:
        if abs(i - j) <= 90:
            pairs.append((a, b, abs(i-j)))
print("=== 近距离同时出现 0x130 与 0x134 的位置 ===")
for a, b, d in pairs[:15]:
    print(f"  0x130@{a:#010x}  0x134@{b:#010x}  相距 {d} 条")
