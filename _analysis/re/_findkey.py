"""_findkey.py - 在进程内存里搜某个 ASCII 字符串（找 fxf 控件系统的变量表）。

用法: python _analysis/re/_findkey.py continueVoice [周围字节=64]
"""
import ctypes
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
_argv = sys.argv
sys.argv = ["_chvol"]
import _chvol as C                                          # noqa: E402
sys.argv = _argv

needle = (sys.argv[1] if len(sys.argv) > 1 else "continueVoice").encode()
around = int(sys.argv[2]) if len(sys.argv) > 2 else 64


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", ctypes.c_ulong), ("RegionSize", ctypes.c_size_t),
                ("State", ctypes.c_ulong), ("Protect", ctypes.c_ulong),
                ("Type", ctypes.c_ulong)]


def main():
    pid = C.find_pid()
    if not pid:
        print("no process")
        return 1
    k32 = C.k32
    h = k32.OpenProcess(0x0400 | 0x0010, False, pid)          # QUERY_INFO | VM_READ
    base = C.module_base(h)
    addr = 0
    MEM_COMMIT, PAGE_GUARD = 0x1000, 0x100
    found = []
    while addr < 0x7FFFFFFF:
        mbi = MBI()
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            break
        size = mbi.RegionSize or 0x1000
        if (mbi.State == MEM_COMMIT and not (mbi.Protect & PAGE_GUARD)
                and mbi.Protect not in (0, 1) and size <= 0x800000):
            buf = ctypes.create_string_buffer(size)
            got = ctypes.c_size_t()
            if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
                raw = buf.raw[:size]
                pos = 0
                while True:
                    i = raw.find(needle, pos)
                    if i < 0:
                        break
                    va = addr + i
                    lo = max(0, i - around)
                    hi = min(len(raw), i + len(needle) + around)
                    ctx = raw[lo:hi]
                    found.append((va, ctx))
                    pos = i + 1
        addr += size
    print("找到 %d 处（exe 自身那份在 %08X）" % (len(found), base + 0x1A7148))
    for (va, ctx) in found:
        print("  VA %08X" % va)
        # 打印 16 字节对齐的 dword，便于看 0/1
        start = va - (va % 4)
        for off in range(start, start + min(len(ctx), 96), 4):
            f = off - (va - around + 0)  # 仅占位
        print("    ctx hex:", ctx[:96].hex())
        print("    ctx txt:", "".join(chr(c) if 32 <= c < 127 else "." for c in ctx[:96]))
    C.k32.CloseHandle(h)
    return 0


sys.exit(main())
