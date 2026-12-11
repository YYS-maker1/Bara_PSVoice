"""Disassemble LoadVoicePack (RVA 0xFF880) to see how the pack name is derived."""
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
        return "?"
    return b[o:o + n].split(b"\x00")[0].decode("cp932", "replace")


md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True

for rva, name in ((0xFF880, "LoadVoicePack"), (0x29810, "PlayVoice"), (0x30AF0, "PlayChannel")):
    va = IMAGEBASE + rva
    print("===== %s @ %x (file %x)" % (name, va, va2off(va)))
    off = va2off(va)
    print("bytes:", b[off:off + 16].hex(" "))
    code = b[off:off + 1200]
    n = 0
    for ins in md.disasm(code, va):
        extra = ""
        if ins.mnemonic == "push" and ins.op_str.startswith("0x"):
            try:
                v = int(ins.op_str, 16)
                s = cstr_at(v)
                if s and s != "?":
                    extra = '   ; "%s"' % s
            except Exception:
                pass
        print("  %08x  %-20s %s %s%s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str, extra))
        n += 1
        if n > 90:
            break
    print()
