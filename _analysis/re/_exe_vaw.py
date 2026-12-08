"""Find and disassemble functions that open .vaw/.vpk/.vtb files."""
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
IMAGEBASE = 0x400000
SECT = [(".text", 0x1000, 0x1603b3, 0x400, 0x160400),
        (".rdata", 0x162000, 0x41b58, 0x160800, 0x41c00),
        (".data", 0x1a4000, 0x75214, 0x1a2400, 0x9c00)]


def va2off(v):
    v -= IMAGEBASE
    for name, va, vsz, ro, rsz in SECT:
        if va <= v < va + rsz:
            return ro + (v - va)
    return None


def off2va(o):
    for name, va, vsz, ro, rsz in SECT:
        if ro <= o < ro + rsz:
            return IMAGEBASE + va + (o - ro)
    return None


def cstr(off, n=48):
    return b[off:off + n].split(b"\x00")[0].decode("cp932", "replace")


md = Cs(CS_ARCH_X86, CS_MODE_32)


def xrefs(va):
    pat = struct.pack("<I", va)
    out, p = [], 0
    while True:
        p = b.find(pat, p)
        if p < 0:
            return out
        o = off2va(p)
        if o is not None and 0x401000 <= o < 0x5613b3:
            out.append(o)
        p += 1


def fnstart(va):
    off = va2off(va)
    for back in range(0, 0x800):
        p = off - back
        if p < 0x400:
            break
        if b[p:p + 3] == b"\x55\x8b\xec" or b[p:p + 2] == b"\x6a\xff":
            return off2va(p)
    return None


def disas(va, count=70):
    code = b[va2off(va):va2off(va) + 1600]
    n = 0
    for ins in md.disasm(code, va):
        print("   %08x  %-18s %s %s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
        n += 1
        if n >= count:
            break


for so in (0x18c8f0, 0x18c900, 0x18c90c, 0x18c91c, 0x18c938, 0x18c8b8, 0x18c8d5):
    va = off2va(so)
    print("== %r  va=%x" % (cstr(so), va))
    xr = xrefs(va)
    print("   xrefs:", [hex(x) for x in xr])
    for x in xr[:3]:
        st = fnstart(x)
        print("   --- fn %s  (xref %x)" % (hex(st) if st else "?", x))
        if st:
            disas(st)
    print()
