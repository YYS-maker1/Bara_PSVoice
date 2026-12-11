import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV, LS = 0x1000, 0x100000, 0x188280
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True
def dump(va0, n, label):
    print("=" * 58)
    print(label, hex(va0))
    o = LO + (va0 - LV)
    jals = []
    for x in md.disasm(B[o:o+n*4], va0):
        s = f"{x.address:#010x}  {x.mnemonic:<7}{x.op_str}"
        if x.mnemonic == "jal":
            t = x.operands[0].imm
            jals.append(t)
            s += f"   -> {t:#x}"
        print(s)
    print("jal 目标:", [hex(t) for t in jals])
# 从引用点往前找函数头（addiu sp,sp,-N）
for va in (0x10B08C, 0x10C594):
    o = LO + (va - LV)
    start = va
    for k in range(0, 120):
        w = struct.unpack("<I", B[o - k*4:o - k*4 + 4])[0]
        if (w >> 16) == 0x27BD and (w & 0x8000):   # addiu $sp,$sp,-x
            start = va - k*4
            break
    print(f"\n引用点 {va:#x} 的函数头约 {start:#x}")
    dump(start, 60, f"函数 @{start:#x}")
