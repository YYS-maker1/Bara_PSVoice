import sys, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV, LS = 0x1000, 0x100000, 0x188280
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True; md.skipdata = True
ins = list(md.disasm(B[LO:LO+LS], LV))
print("指令数", len(ins))

BR = {"beq", "bne", "beqz", "bnez", "beql", "bnel", "slti", "sltiu", "slt", "sltu"}
score = []
win = 100
for s in range(0, len(ins), win // 2):
    chunk = ins[s:s+win]
    c = 0
    for x in chunk:
        try:
            if x.id == 0 or x.mnemonic not in BR or not x.operands:
                continue
            for op in x.operands:
                if op.type == 2 and 0 <= op.imm <= 0x40:
                    c += 1; break
        except Exception:
            pass
    score.append((c, chunk[0].address))
score.sort(reverse=True)
print("=== 比较链最密集的窗口 (count, 起始VA) ===")
for c, a in score[:12]:
    print(f"  {c:>3}  {a:#010x}")
