"""Annotate the DirectSound call-stack RVAs captured from the live game."""
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
IB = 0x400000
SECT = [(".text", 0x1000, 0x1603b3, 0x400, 0x160400),
        (".rdata", 0x162000, 0x41b58, 0x160800, 0x41c00),
        (".data", 0x1a4000, 0x75214, 0x1a2400, 0x9c00)]


def va2off(v):
    v -= IB
    for n, va, vsz, ro, rsz in SECT:
        if va <= v < va + rsz:
            return ro + (v - va)
    return None


def cstr(va, n=40):
    o = va2off(va)
    if o is None or o < 0 or o + n > len(b):
        return None
    s = b[o:o + n].split(b"\x00")[0]
    if len(s) < 4:
        return None
    try:
        t = s.decode("cp932")
    except Exception:
        return None
    if sum(1 for c in t if c.isprintable()) < len(t) * 0.9:
        return None
    return t


md = Cs(CS_ARCH_X86, CS_MODE_32)

RVA = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0x4C68E
target = IB + RVA
off = va2off(target)
if off is None:
    print("bad rva")
    sys.exit(1)

# walk back to a prologue
start = None
for back in range(0, 0xC00):
    p = off - back
    if p < 0x400:
        break
    if b[p:p + 3] == b"\x55\x8b\xec":
        start = p
        break
print("RVA %X  file %X  fn start file %s -> RVA %s" % (
    RVA, off, hex(start) if start else "?", hex(start - 0x400 + 0x1000) if start else "?"))
if start is None:
    sys.exit(0)
code = b[start:off + 0x60]
n = 0
for ins in md.disasm(code, IB + 0x1000 + (start - 0x400)):
    ex = ""
    if ins.op_str.startswith("0x"):
        try:
            s = cstr(int(ins.op_str, 16))
            if s:
                ex = '   ; "%s"' % s
        except Exception:
            pass
    mark = "  <<<" if ins.address == target else ""
    print("  %08x (rva %05X) %-16s %s %s%s%s" % (
        ins.address, ins.address - IB, ins.bytes.hex(), ins.mnemonic, ins.op_str, ex, mark))
    n += 1
    if n > 4000:
        break
