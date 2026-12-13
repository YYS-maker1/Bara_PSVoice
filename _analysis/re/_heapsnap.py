"""_heapsnap.py - 全堆快照差分（找"点一下界面才变"的字段）。

save: 把所有 MEM_PRIVATE、可读、无 guard、<=8MB 的区块存到 _snap/heap_*.bin + 索引
diff: 重新读同样的区块，只报"两边都是 0..3 且不相等"的 dword（典型的开关量）

用法: python _analysis/re/_heapsnap.py save|diff
"""
import ctypes
import os
import struct
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
_argv = sys.argv
sys.argv = ["_chvol"]
import _chvol as C                                          # noqa: E402
sys.argv = _argv

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_snap")
INDEX = os.path.join(OUT, "heap_index.txt")


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", ctypes.c_ulong), ("RegionSize", ctypes.c_size_t),
                ("State", ctypes.c_ulong), ("Protect", ctypes.c_ulong),
                ("Type", ctypes.c_ulong)]


def regions(h):
    out = []
    addr = 0
    while addr < 0x7FFFFFFF:
        m = MBI()
        if not C.k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m),
                                    ctypes.sizeof(m)):
            break
        size = m.RegionSize or 0x1000
        # MEM_PRIVATE(0x20000) / MEM_MAPPED(0x40000)；跳过 image(0x1000000) 和 guard
        if (m.State == 0x1000 and m.Type in (0x20000, 0x40000)
                and not (m.Protect & 0x100) and m.Protect not in (0, 1)
                and 0 < size <= 0x800000):
            out.append((addr, size))
        addr += size
    return out


def read(h, addr, size):
    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t()
    if not C.k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
        return None
    return buf.raw[:got.value]


def main():
    pid = C.find_pid()
    h = C.k32.OpenProcess(0x0400 | 0x0010, False, pid)
    regs = regions(h)
    print("私有可读区块 %d 个" % len(regs))

    if sys.argv[1] == "save":
        os.makedirs(OUT, exist_ok=True)
        idx = []
        for i, (addr, size) in enumerate(regs):
            blob = read(h, addr, size)
            if not blob:
                continue
            open(os.path.join(OUT, "heap_%04d.bin" % i), "wb").write(blob)
            idx.append("%d %d %d" % (i, addr, len(blob)))
        open(INDEX, "w").write("\n".join(idx))
        print("存了 %d 块，索引 %s" % (len(idx), INDEX))
        return 0

    prev_idx = [l.split() for l in open(INDEX).read().splitlines() if l.strip()]
    total = 0
    for (i, addr, size) in prev_idx:
        i, addr, size = int(i), int(addr), int(size)
        oldp = os.path.join(OUT, "heap_%04d.bin" % i)
        if not os.path.exists(oldp):
            continue
        old = open(oldp, "rb").read()
        new = read(h, addr, size)
        if not new or len(new) != len(old):
            continue
        n = len(old) // 4 * 4
        a = np.frombuffer(old[:n], dtype=np.uint32)
        b = np.frombuffer(new[:n], dtype=np.uint32)
        diff = np.nonzero(a != b)[0]
        for k in diff:
            x, y = int(a[k]), int(b[k])
            if x <= 3 and y <= 3:
                print("  %08X  %d -> %d" % (addr + int(k) * 4, x, y))
                total += 1
    print("小值差异 %d 处" % total)
    C.k32.CloseHandle(h)
    return 0


sys.exit(main())
