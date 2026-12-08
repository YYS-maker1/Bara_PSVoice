"""Find xrefs to interesting engine strings in Bara_re.exe and disassemble around them."""
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
IMAGEBASE = 0x400000
SECS = [
    (".text", 0x1000, 0x1603b3, 0x400, 0x160400),
    (".rdata", 0x162000, 0x41b58, 0x160800, 0x41c00),
    (".data", 0x1a4000, 0x75214, 0x1a2400, 0x9c00),
]


def off2va(off):
    for name, va, vsz, ro, rsz in SECS:
        if ro <= off < ro + rsz:
            return IMAGEBASE + va + (off - ro)
    return None


def va2off(v):
    v -= IMAGEBASE
    for name, va, vsz, ro, rsz in SECS:
        if va <= v < va + vsz:
            return ro + (v - va)
    return None


def find(pattern):
    out = []
    pos = 0
    while True:
        p = b.find(pattern, pos)
        if p < 0:
            return out
        out.append(p)
        pos = p + 1


md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = False

TEXT_VA0 = IMAGEBASE + 0x1000
TEXT_VA1 = IMAGEBASE + 0x1000 + 0x1603b3


def xrefs_to_va(va, limit=20):
    pat = struct.pack("<I", va)
    hits = []
    for p in find(pat):
        if 0x400 <= p < 0x160400:
            hits.append(p)
    return hits


def disas(va, n=80, back=0x40):
    off = va2off(va - back)
    if off is None:
        print("bad va", hex(va))
        return
    start = va - back
    code = b[off:off + 800]
    for ins in md.disasm(code, start):
        print("%08x  %-24s %s %s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
        n -= 1
        if n <= 0:
            break


targets = [b"\nLoad : PlayVoice", b"voiceflag", b"cdvaw", b".vpk", b".vtb", b"ScriptSize",
           b"subSubScriptSize", b"spt\\%s.spt"]
for t in targets:
    ps = find(t)
    for p in ps[:3]:
        va = off2va(p)
        print("== %r off=%x va=%x" % (t, p, va))
        xr = xrefs_to_va(va)
        print("   xrefs:", [hex(x) for x in xr[:10]])
        for x in xr[:2]:
            print("   --- disasm around %x" % (IMAGEBASE + 0x1000 + (x - 0x400)))
            disas(IMAGEBASE + 0x1000 + (x - 0x400), n=14, back=0x20)
    print()
