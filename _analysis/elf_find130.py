import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV, LS = 0x1000, 0x100000, 0x188280
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True
ins = list(md.disasm(B[LO:LO+LS], LV))
print("指令数", len(ins))
hits = collections.defaultdict(list)
for x in ins:
    if x.id == 0:
        continue
    if not x.operands:
        continue
    for op in x.operands:
        if op.type == 3 and op.mem.disp in (0x130, 0x134):   # IMM
            hits[op.mem.disp].append((x.address, x.mnemonic, x.op_str))
for d in (0x130, 0x134):
    print(f"\n=== disp {d:#x}: {len(hits[d])} 处 ===")
    for a, m, o in hits[d][:25]:
        print(f"  {a:#010x}  {m:<7}{o}")

