"""_vt_dump.py — 打印某个 vftable 里的函数指针（文件 VA），用来顺着 `call [eax+0x50]` 往下挖。

用法：
    python _vt_dump.py <exe> <vftable 的文件 VA(hex)> [条目数]
例：
    python _vt_dump.py ../../Bara_re.exe 0x568CF0 40
"""
import struct
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent))
from _vt_imports import parse, va2off  # noqa: E402


def main():
    exe = sys.argv[1]
    vt = int(sys.argv[2], 16)
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 32
    data, imagebase, secs, imports = parse(exe)
    off = va2off(secs, imagebase, vt)
    print("imagebase=%08X vftable=%08X off=%X" % (imagebase, vt, off))
    for i in range(n):
        raw = data[off + i * 4: off + i * 4 + 4]
        if len(raw) < 4:
            break
        p = struct.unpack("<I", raw)[0]
        # 只打印落在代码段里的（其余当数据/结束）
        mark = "" if 0x401000 <= p < 0x5A0000 else "   (非代码)"
        print("  [+%02X] slot %2d -> %08X%s" % (i * 4, i, p, mark))


main()
