import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
P = r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90"
B = open(P, "rb").read()
LOAD_OFF, LOAD_VA, LOAD_SZ = 0x1000, 0x100000, 0x188280
def va2off(va):
    return LOAD_OFF + (va - LOAD_VA)
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True
for name, va0, n in (("sys.vmc 引用处", 0x10B040, 70), ("op.vmc 引用处", 0x10C540, 70)):
    print("=" * 62)
    print(name, hex(va0))
    o = va2off(va0)
    for x in md.disasm(B[o:o + n*4], va0):
        extra = ""
        if x.mnemonic == "jal":
            extra = "   <-- 调用"
        print(f"{x.address:#010x}  {x.mnemonic:<8}{x.op_str}{extra}")
