"""_findfn.py — 给一个函数内部的 VA，往前找函数起点（55 8B EC），
再在数据段里找"哪个 vftable 引用了这个起点"，并算出槽号。

用法：
    python _findfn.py <exe> <内部 VA(hex)> [往前找多少字节]
"""
import struct
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent))
from _vt_imports import parse, va2off  # noqa: E402


def off2va(secs, imagebase, off):
    for name, vaddr, vsize, rptr, rsize in secs:
        if rptr <= off < rptr + rsize:
            return imagebase + vaddr + (off - rptr)
    return None


def is_code(p):
    return 0x401000 <= p < 0x5A0000


def main():
    exe = sys.argv[1]
    va = int(sys.argv[2], 16)
    back = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x800
    data, imagebase, secs, imports = parse(exe)
    off = va2off(secs, imagebase, va)

    start = None
    for i in range(off, max(0, off - back), -1):
        if data[i] == 0x55 and data[i + 1] == 0x8B and data[i + 2] == 0xEC:
            start = i
            break
    if start is None:
        print("没找到 55 8B EC 前序")
        return
    sva = off2va(secs, imagebase, start)
    print("函数起点 = %08X（距离目标 -%X）" % (sva, off - start))

    for name, vaddr, vsize, rptr, rsize in secs:
        for i in range(rptr, rptr + rsize - 4, 4):
            if struct.unpack("<I", data[i:i + 4])[0] != sva:
                continue
            a = i
            while a - 4 >= rptr and is_code(struct.unpack("<I", data[a - 4:a])[0]):
                a -= 4
            b = i
            while b + 8 <= rptr + rsize and is_code(struct.unpack("<I", data[b + 4:b + 8])[0]):
                b += 4
            run = (b - a) // 4 + 1
            slot = (i - a) // 4
            print("  段 %08X..%08X（%d 项），本次落在槽 %d (+%02X)" %
                  (off2va(secs, imagebase, a), off2va(secs, imagebase, b), run, slot, slot * 4))
            if run >= 4:
                print("    → vftable = %08X，槽 +%02X = slot %d" %
                      (off2va(secs, imagebase, a), slot * 4, slot))


main()
