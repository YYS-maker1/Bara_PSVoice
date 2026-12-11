"""Find code that uses the loaded-voice-pack table (0x60e594 / 0x60e5b0)."""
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


def cstr_at(va, n=48):
    o = va2off(va)
    if o is None:
        return None
    s = b[o:o + n].split(b"\x00")[0]
    if not s or sum(1 for c in s if 32 <= c < 127 or 0x81 <= c <= 0x9f or 0xe0 <= c <= 0xef) < len(s):
        return None
    try:
        return s.decode("cp932")
    except Exception:
        return None


md = Cs(CS_ARCH_X86, CS_MODE_32)


def xrefs(va, lo=0x400, hi=0x160400):
    pat = struct.pack("<I", va)
    out, p = [], 0
    while True:
        p = b.find(pat, p)
        if p < 0:
            return out
        if lo <= p < hi:
            out.append(p)
        p += 1


def fnstart(off):
    for back in range(0, 0xC00):
        p = off - back
        if p < 0x400:
            break
        if b[p:p + 3] == b"\x55\x8b\xec":
            return p
    return None


def disas(off, count=45, annotate=True):
    n = 0
    for ins in md.disasm(b[off:off + 900], IMAGEBASE + 0x1000 + (off - 0x400)):
        extra = ""
        if annotate and ins.mnemonic in ("push", "mov", "lea", "call") and ins.op_str.startswith("0x"):
            try:
                v = int(ins.op_str, 16)
                s = cstr_at(v)
                if s:
                    extra = '   ; "%s"' % s
            except Exception:
                pass
        print("   %08x  %-16s %s %s%s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str, extra))
        n += 1
        if n >= count:
            break


for gva in (0x60E594, 0x60E5B0):
    print("===== refs to %08x" % gva)
    for off in xrefs(gva):
        st = fnstart(off)
        va = IMAGEBASE + 0x1000 + (off - 0x400)
        print("  ref at file %x (va %x) fn=%s" % (off, va, hex(IMAGEBASE + 0x1000 + (st - 0x400)) if st else "?"))
        if st:
            disas(st, 40)
        print()
