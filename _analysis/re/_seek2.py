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
# 0x533a04 实际实现从 0x533a24 开始（跳过 null 检查）；0x533b6f 从 0x533b8f 开始
for va,name,cnt in ((0x533a24,"0x533a04 body (ftell?)",60),(0x533b8f,"0x533b6f body (fseek?)",60)):
    off=va2off(va); code=b[off:off+cnt*8]
    print(f"===== {name} @{va:x} =====")
    for ins in md.disasm(code,va):
        extra=""
        if ins.mnemonic in ("call","jmp") and ins.op_str.startswith("0x"):
            extra="  ; -> sub_%X" % int(ins.op_str,16)
        if ins.mnemonic=="call" and "[" in ins.op_str:
            extra="  ; [import?]"
        print("  %08x  %-20s %s %s%s"%(ins.address,ins.bytes.hex(),ins.mnemonic,ins.op_str,extra))
        if ins.mnemonic.startswith("ret") and ins.address>va+0x10: break
    print()
