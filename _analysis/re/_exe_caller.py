"""Given captured return-address RVAs, print the calling instructions and the call target."""
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
IB = 0x400000
md = Cs(CS_ARCH_X86, CS_MODE_32)


def rva2off(r):
    return 0x400 + (r - 0x1000)


def off2rva(o):
    return o - 0x400 + 0x1000


def fnstart_cc(off):
    """walk back over int3/nop padding to the first byte after the padding"""
    p = off
    while p > 0x400:
        if b[p - 1] in (0xCC, 0x90):
            p -= 1
            continue
        break
    return p


for arg in sys.argv[1:]:
    r = int(arg, 16)
    o = rva2off(r)
    print("=== ret rva %05X (file %X)" % (r, o))
    # the call that produced this return address is the E8 5 bytes earlier
    co = o - 5
    if b[co] == 0xE8:
        rel = struct.unpack_from("<i", b, co + 1)[0]
        tgt = off2rva(co + 5 + rel)
        print("   call at rva %05X -> target rva %05X" % (off2rva(co), tgt))
    elif b[co - 1] == 0xFF or b[co] in (0xFF,):
        print("   indirect call before return")
    else:
        print("   no direct call found; bytes:", b[co - 4:co + 5].hex(" "))
    # print 12 instructions ending at the return address
    st = fnstart_cc(o - 0x80)
    code = b[st:o + 0x20]
    lines = []
    for ins in md.disasm(code, IB + off2rva(st)):
        lines.append("   %08x (rva %05X) %-14s %s %s" % (
            ins.address, ins.address - IB, ins.bytes.hex(), ins.mnemonic, ins.op_str))
    for l in lines[-14:]:
        print(l)
    print()
