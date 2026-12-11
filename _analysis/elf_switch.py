import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN

P = r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90"
B = open(P, "rb").read()
LOAD_OFF, LOAD_VA, LOAD_SZ = 0x1000, 0x100000, 0x188280
code = B[LOAD_OFF:LOAD_OFF+LOAD_SZ]
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True

ins = list(md.disasm(code, LOAD_VA))
print("指令数", len(ins))

def va2off(va):
    return LOAD_OFF + (va - LOAD_VA) if LOAD_VA <= va < LOAD_VA + LOAD_SZ else None

def rd_u32(va):
    o = va2off(va)
    if o is None or o + 4 > len(B):
        return None
    return struct.unpack("<I", B[o:o+4])[0]

# 找 switch：jr rt，前面 6 条内出现 lw rt, off(base)，且 base 由 addu 得到（含 sll）
cands = []
for i, x in enumerate(ins):
    if x.mnemonic != "jr" or not x.operands:
        continue
    rt = x.operands[0].reg
    for j in range(max(0, i-7), i):
        y = ins[j]
        if y.mnemonic == "lw" and y.operands[0].reg == rt and len(y.operands) >= 2:
            mem = y.operands[1].mem
            base_va = mem.base
            # 往回找 lui/addiu 构造 base
            tva = None
            for k in range(max(0, j-8), j):
                z = ins[k]
                if z.mnemonic == "lui" and z.operands[0].reg == base_va:
                    hi = z.operands[1].imm
                    tva = (hi << 16) & 0xFFFFFFFF
                elif tva is not None and z.mnemonic == "addiu" and z.operands[0].reg == base_va:
                    tva = (tva + (z.operands[1].imm if z.operands[1].imm < 0x8000 else z.operands[1].imm - 0x10000)) & 0xFFFFFFFF
                    break
            if tva is None and mem.disp is not None:
                tva = None
            cands.append((ins[i-7].address if i >= 7 else 0, x.address, tva, mem.disp))
            break

seen = set()
print("候选 switch（jr + 表地址）:")
for start, jra, tva, disp in cands:
    if tva is None or (tva, disp) in seen:
        continue
    seen.add((tva, disp))
    base = (tva + disp) & 0xFFFFFFFF
    vals = []
    for k in range(48):
        v = rd_u32(base + k*4)
        if v is None:
            break
        vals.append(v)
    # 只保留"表项都落在代码段"的
    good = [v for v in vals[:48] if LOAD_VA <= v < LOAD_VA + 0x120000]
    if len(good) >= 8:
        print(f"  jr @{jra:#010x}  table@{base:#010x}  前 12 项: {[hex(v) for v in vals[:12]]}")

