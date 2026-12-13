import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe","rb").read()
IB=0x400000
SECT=[(".text",0x1000,0x1603b3,0x400,0x160400),(".rdata",0x162000,0x41b58,0x160800,0x41c00),(".data",0x1a4000,0x75214,0x1a2400,0x9c00)]
def va2off(v):
    v-=IB
    for n,va,vsz,ro,rsz in SECT:
        if va<=v<va+rsz: return ro+(v-va)
    return None
md=Cs(CS_ARCH_X86,CS_MODE_32); md.detail=True
for va,name in ((0x533a04,"0x533a04"),(0x533b6f,"0x533b6f"),(0x533d90,"0x533d90(fread?)"),(0x545966,"0x545966(malloc?)"),(0x545961,"0x545961(free?)")):
    off=va2off(va); code=b[off:off+0x180]
    print(f"===== {name} @{va:x} =====")
    for ins in md.disasm(code,va):
        print("  %08x  %-20s %s %s"%(ins.address,ins.bytes.hex(),ins.mnemonic,ins.op_str))
        if ins.mnemonic.startswith("ret") and ins.address>va+0x10: break
    print()
