"""_bltab.py — 摸清履历那张"每视觉行 16 字节 voice id 表"的边界。

判据：表的每一格（16 字节）首字节是被"清过"的 0；表外通常是随机数据，
      16 字节对齐位置上连续出 0 的概率极低。所以从某个已知槽往两边走，
      数"16 对齐处首字节 == 0"的连续长度，就能定出表头/表尾。

用法：
    python _bltab.py <已知槽地址(hex)> [最多往两边找多少格]
"""
import ctypes
import struct
import subprocess
import sys
from ctypes import wintypes as w

k32 = ctypes.WinDLL("kernel32", use_last_error=True)


def open_proc(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    rows = [p.strip('"') for p in out.splitlines()[0].split('","')]
    h = k32.OpenProcess(0x0410, False, int(rows[1]))
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def read(h, addr, size):
    buf = (ctypes.c_char * size)()
    got = ctypes.c_size_t()
    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
        return bytes(buf[:got.value])
    return None


def slot_has_flag0(h, addr):
    b = read(h, addr, 1)
    return bool(b) and b[0] == 0


def main():
    h = open_proc()
    slot = int(sys.argv[1], 16)
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    slot -= slot % 16

    # 往前走
    lo = slot
    n = 0
    while n < limit:
        if not slot_has_flag0(h, lo - 16):
            break
        lo -= 16
        n += 1
    # 往后走
    hi = slot
    m = 0
    while m < limit:
        if not slot_has_flag0(h, hi + 16):
            break
        hi += 16
        m += 1

    print("已知槽 %08X" % slot)
    print("  往前 %d 格 → 表头大约 %08X" % (n, lo))
    print("  往后 %d 格 → 表尾大约 %08X" % (m, hi))
    print("  累计 %d 格（约 %d 行）" % ((hi - lo) // 16 + 1, (hi - lo) // 16 + 1))

    # 打印整张表里"有内容"的格子
    print("\n  非空槽（首字节 != 0 → 该行有 voice id）：")
    a = lo
    while a <= hi:
        d = read(h, a, 16)
        if not d:
            break
        if d[0] != 0:
            txt = "".join(chr(c) if 32 <= c < 127 else "." for c in d)
            print("    [%3d] %08X  %-16s  %s" % ((a - lo) // 16, a, d.hex(), txt))
        a += 16


main()
