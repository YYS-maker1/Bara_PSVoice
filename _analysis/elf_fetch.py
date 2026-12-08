import sys, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV, LS = 0x1000, 0x100000, 0x188280
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True; md.skipdata = True
ins = list(md.disasm(B[LO:LO+LS], LV))
print("指令数", len(ins))

def ok(x):
    try:
        return x.id != 0 and x.operands
    except Exception:
        return False

hits = []
for i, x in enumerate(ins):
    if not ok(x) or x.mnemonic != "addiu":
        continue
    ops = x.operands
    if len(ops) != 2:
        continue
    if ops[0].type != 1 or ops[1].type != 2:   # reg, imm
        continue
    if ops[0].reg != ops[1].reg or ops[1].imm != 4:
        continue
    # 往回 6 条内是否有 lw Rx, ($Rx)  (取一个字)
    fetch = False
    for k in range(max(0, i-6), i):
        y = ins[k]
        if not ok(y) or y.mnemonic != "lw" or len(y.operands) < 2:
            continue
        if y.operands[0].type == 1 and y.operands[1].type == 3:
            if y.operands[0].reg == y.operands[1].mem.base:
                fetch = True
    if not fetch:
        continue
    # 往回 60 条内是否有读 0x130 字段
    near130 = None
    for k in range(max(0, i-60), i):
        y = ins[k]
        if not ok(y) or y.mnemonic not in ("lw",):
            continue
        for op in y.operands:
            if op.type == 3 and op.mem.disp == 0x130:
                near130 = y.address
    if near130:
        hits.append((x.address, near130))

print("fetch+advance 且 60 条内读 0x130 的位置:", len(hits))
for a, f in hits[:20]:
    print(f"  推进@{a:#010x}  读0x130@{f:#010x}")
