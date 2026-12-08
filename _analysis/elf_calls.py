import sys, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
B = open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90", "rb").read()
LO, LV, LS = 0x1000, 0x100000, 0x188280
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True; md.skipdata = True
ins = list(md.disasm(B[LO:LO+LS], LV))
print("指令数", len(ins))
TARGETS = {0x14C700: "LoadScript", 0x152938: "ResolveLabel", 0x14CA68: "ReadVmc"}
callers = collections.defaultdict(list)
for x in ins:
    try:
        if x.id == 0 or not x.operands:
            continue
        if x.mnemonic == "jal" and x.operands[0].type == 2:
            t = x.operands[0].imm
            if t in TARGETS:
                callers[t].append(x.address)
    except Exception:
        pass
for t, nm in TARGETS.items():
    print(f"{nm} {t:#x}: {len(callers[t])} 个调用点 {[hex(a) for a in callers[t][:12]]}")
