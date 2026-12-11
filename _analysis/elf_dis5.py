import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV = 0x1000, 0x100000
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True; md.skipdata = True
o = LO + (0x152938 - LV)
n = 0
for x in md.disasm(B[o:o+0x100], 0x152938):
    m = "  *" if x.mnemonic in ("beq","bne","beqz","bnez","slti","sltiu","lw","sw","jal","jr") else ""
    print(f"{x.address:#010x}  {x.mnemonic:<7}{x.op_str}{m}")
    n += 1
    if n > 46:
        break
