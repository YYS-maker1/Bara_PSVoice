"""_lin.py — 从某个 VA 做线性扫描反汇编（遇到解不出的字节就跳过 1 字节继续），
方便看 capstone 在 _dis1.py 里"卡住"之后剩下的那段代码。

用法：
    python _lin.py <exe> <起始 VA(hex)> <指令数> [遇到无效字节最多跳过几次]
"""
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_X86, CS_MODE_32

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent))
from _vt_imports import parse, va2off  # noqa: E402


def main():
    exe = sys.argv[1]
    va = int(sys.argv[2], 16)
    want = int(sys.argv[3]) if len(sys.argv) > 3 else 60
    data, imagebase, secs, imports = parse(exe)
    off = va2off(secs, imagebase, va)
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = False

    cur_va, cur_off = va, off
    printed = 0
    while printed < want and cur_off < len(data):
        got = None
        for ins in md.disasm(data[cur_off:cur_off + 16], cur_va):
            got = ins
            break
        if got is None:
            print("  %08X  (数据/无效 %02X)" % (cur_va, data[cur_off]))
            cur_va += 1
            cur_off += 1
            continue
        print("%08X  %-8s %s" % (got.address, got.mnemonic, got.op_str))
        cur_va += got.size
        cur_off += got.size
        printed += 1


main()
