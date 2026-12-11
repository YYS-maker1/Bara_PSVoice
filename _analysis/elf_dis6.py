import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV = 0x1000, 0x100000
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True; md.skipdata = True
va = int(sys.argv[1], 16)
cnt = int(sys.argv[2]) if len(sys.argv) > 2 else 44
o = LO + (va - LV)
n = 0
for x in md.disasm(B[o:o + cnt * 4 + 16], va):
    print(f"{x.address:#010x}  {x.mnemonic:<7}{x.op_str}")
    n += 1
    if n >= cnt:
        break
