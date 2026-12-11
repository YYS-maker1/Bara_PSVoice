"""_hex.py — 定长 hexdump（文件 VA 口径），带附近指令对齐提示。

用法：
    python _hex.py <exe> <起始 VA(hex)> <字节数> [对齐提示 VA]
"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent))
from _vt_imports import parse, va2off  # noqa: E402


def main():
    exe = sys.argv[1]
    va = int(sys.argv[2], 16)
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 64
    data, imagebase, secs, imports = parse(exe)
    off = va2off(secs, imagebase, va)
    blob = data[off:off + n]
    for r in range(0, n, 16):
        chunk = blob[r:r + 16]
        hs = " ".join("%02X" % b for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print("%08X  %-47s  %s" % (va + r, hs, asc))


if __name__ == "__main__":
    main()
