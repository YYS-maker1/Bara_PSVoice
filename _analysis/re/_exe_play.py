"""Locate CScriptVoiceControl::Play and disassemble it."""
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
IMAGEBASE = 0x400000
TEXT_VA, TEXT_RAW, TEXT_SIZE = 0x1000, 0x400, 0x1603b3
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


def cstr(off, n=64):
    return b[off:off + n].split(b"\x00")[0].decode("cp932", "replace")


md = Cs(CS_ARCH_X86, CS_MODE_32)


def xrefs(va):
    pat = struct.pack("<I", va)
    out = []
    p = 0
    while True:
        p = b.find(pat, p)
        if p < 0:
            return out
        if TEXT_RAW <= p < TEXT_RAW + TEXT_SIZE:
            out.append(off2va(p))
        p += 1


for so in (0x18ceb9, 0x18ced9, 0x18cefd):
    va = off2va(so)
    print("== string %r file=%x va=%x" % (cstr(so), so, va))
    xr = xrefs(va)
    print("   xrefs:", [hex(x) for x in xr])
    for x in xr[:2]:
        # find prologue before
        off = va2off(x)
        start = None
        for back in range(0, 0x600):
            p = off - back
            if b[p:p + 3] == b"\x55\x8b\xec":
                start = off2va(p)
                break
        print("   --- fn at %s (xref at %x)" % (hex(start) if start else "?", x))
        if start:
            code = b[va2off(start):va2off(start) + 2000]
            n = 0
            for ins in md.disasm(code, start):
                print("     %08x  %-18s %s %s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
                n += 1
                if n > 150:
                    break
