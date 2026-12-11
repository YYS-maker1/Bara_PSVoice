"""Disassemble Bara_re.exe functions with prologue detection."""
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
IMAGEBASE = 0x400000
TEXT_VA = 0x1000
TEXT_RAW = 0x400
TEXT_SIZE = 0x1603b3


def va2off(v):
    return TEXT_RAW + (v - IMAGEBASE - TEXT_VA)


def off2va(o):
    return IMAGEBASE + TEXT_VA + (o - TEXT_RAW)


def find_prev_prologue(va, limit=0x400):
    off = va2off(va)
    for back in range(0, limit):
        p = off - back
        if p < TEXT_RAW:
            break
        if b[p:p + 3] == b"\x55\x8b\xec":
            return off2va(p)
    return None


md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True
md.skipdata = True


def disas(va, count=200):
    off = va2off(va)
    code = b[off:off + 2400]
    n = 0
    for ins in md.disasm(code, va):
        print("%08x  %-20s %s %s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
        n += 1
        if n >= count:
            break


VA = 0x42e208
start = find_prev_prologue(VA)
print("prologue before %08x -> %s" % (VA, hex(start) if start else None))
if start:
    disas(start, 150)
