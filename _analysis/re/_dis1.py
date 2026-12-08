"""Disassemble a VA range of Bara_re.exe with capstone.

Usage: python _dis1.py <exe> <VA-hex> [count]
"""
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _vt_imports import parse, va2off  # noqa: E402

exe, va = sys.argv[1], int(sys.argv[2], 16)
count = int(sys.argv[3]) if len(sys.argv) > 3 else 40
data, imagebase, secs, imports = parse(exe)
off = va2off(secs, imagebase, va)
code = data[off:off + count * 8]
md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = False
n = 0
for ins in md.disasm(code, va):
    extra = ""
    if ins.mnemonic == "call" and ins.op_str.startswith("dword ptr ["):
        try:
            tgt = int(ins.op_str[12:-1], 16)
            if tgt in imports:
                extra = "   ; " + imports[tgt]
        except ValueError:
            pass
    print("%08X  %-8s %s%s" % (ins.address, ins.mnemonic, ins.op_str, extra))
    n += 1
    if n >= count or ins.mnemonic.startswith("ret"):
        break
