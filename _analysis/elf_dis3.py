import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV, LS = 0x1000, 0x100000, 0x188280
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True
def dump(va0, n):
    o = LO + (va0 - LV)
    for x in md.disasm(B[o:o+n*4], va0):
        mark = ""
        if x.mnemonic in ("beq", "bne", "beqz", "bnez", "slti", "sltiu", "slt", "jal"):
            mark = "   *"
        print(f"{x.address:#010x}  {x.mnemonic:<7}{x.op_str}{mark}")
dump(0x14C700, 110)
