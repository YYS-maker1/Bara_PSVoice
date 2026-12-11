import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
RAM=open(r"D:\Cyc Rose\Bara_re\_analysis\ee_ram.bin","rb").read()
VMC=open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\op.vmc.bin","rb").read()
BASE=14755200; LO=BASE; HI=BASE+len(VMC)
md=Cs(CS_ARCH_MIPS, CS_MODE_MIPS32|CS_MODE_LITTLE_ENDIAN); md.detail=True; md.skipdata=True
def what(off):
    e=off
    while e<len(VMC) and VMC[e]!=0 and e-off<40: e+=1
    try: s=VMC[off:e].decode("cp932")
    except Exception: return ""
    return s.replace("\r\n","⏎")[:30] if s and all(ord(c)>=32 for c in s) else ""
start=0x163F60
for x in md.disasm(RAM[start:start+0x60], start):
    note=""
    for op in (x.operands or []):
        if op.type==2:
            v=op.imm & 0xFFFFFFFF
            if LO<=v<HI: note=f"   ; → op.vmc+{v-LO:#07x} {what(v-LO)!r}"
    print(f"{x.address:#08x}  {x.mnemonic:<7}{x.op_str}{note}")
