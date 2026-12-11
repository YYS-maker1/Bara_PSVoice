"""Disassemble the voice-loading function in Bara_re.exe and find its callers."""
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


md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True


def disas(va, count=60, back=0):
    off = va2off(va - back)
    code = b[off:off + 1200]
    res = []
    for ins in md.disasm(code, va - back):
        res.append(ins)
        if len(res) >= count:
            break
    for ins in res:
        note = ""
        if ins.mnemonic == "call" or ins.mnemonic == "jmp":
            note = ""
        print("%08x  %-22s %s %s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
    return res


# the function containing the "Load : PlayVoice" push at 0x42e208
print("=== around 0x42e208")
disas(0x42e160, count=70)
