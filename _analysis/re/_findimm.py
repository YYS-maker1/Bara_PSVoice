"""_findimm.py — 在 .text 里搜一个 32 位立即数（比如 vftable 地址），找"谁把 vftable 写进对象"。

用法：
    python _findimm.py <exe> <hexvalue> [hexvalue2 ...]

对每个命中，把命中所在指令前 6 条、后 6 条反汇编出来（方便看构造函数/初始化）。
"""
import struct
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_X86, CS_MODE_32

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent))
from _vt_imports import parse  # noqa: E402


def sec_of(secs, imagebase, va):
    for name, vaddr, vsize, rptr, rsize in secs:
        if vaddr <= va - imagebase < vaddr + max(vsize, rsize):
            return rptr + (va - imagebase - vaddr)
    return None


def dis_range(md, data, secs, imagebase, va_from, num, back=0):
    off = sec_of(secs, imagebase, va_from)
    if off is None:
        return
    for ins in md.disasm(data[off:off + 64], va_from):
        print("   %08X  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
        num -= 1
        if num <= 0:
            break


def main():
    exe = sys.argv[1]
    vals = [int(x, 16) for x in sys.argv[2:]]
    data, imagebase, secs, imports = parse(exe)
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    for val in vals:
        print("\n##### 立即数 %08X #####" % val)
        needle = struct.pack("<I", val)
        n = 0
        for name, vaddr, vsize, rptr, rsize in secs:
            if name != ".text":
                continue
            blob = data[rptr:rptr + rsize]
            i = blob.find(needle)
            while i != -1:
                n += 1
                va = imagebase + vaddr + i
                # 找"哪条指令正好盖住这 4 字节立即数"
                print("\n=== 命中 @ %08X ===" % va)
                for start in range(i - 8, i + 1):
                    if start < 0:
                        continue
                    cur = rptr + start
                    seq = []
                    for _ in range(4):
                        got = None
                        for ins in md.disasm(data[cur:cur + 16], imagebase + vaddr + (cur - rptr)):
                            got = ins
                            break
                        if got is None:
                            break
                        seq.append(got)
                        cur += got.size
                        if cur - rptr >= i + 4:
                            break
                    if cur - rptr == i + 4 and seq:
                        for ins in seq:
                            print("   %08X  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
                        print("   ---- 后续 ----")
                        dis_range(md, data, secs, imagebase, imagebase + vaddr + (cur - rptr), 8)
                        i = blob.find(needle, i + 1)
                        break
                else:
                    i = blob.find(needle, i + 1)
        print("\n共 %d 处" % n)


if __name__ == "__main__":
    main()
