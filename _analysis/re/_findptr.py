"""_findptr.py — 在进程里找"哪个 dword 等于/接近某个地址"，用来顺着
`[esi+0x1E0]` 这种字段反推对象。

用法：
    python _findptr.py <目标地址(hex)> [容差(hex, 默认 0x200)] [要求16字节对齐 1/0]
"""
import ctypes
import struct
import sys
import subprocess
from ctypes import wintypes as w

k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", w.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", w.DWORD), ("Protect", w.DWORD), ("Type", w.DWORD)]


def open_proc(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    rows = [p.strip('"') for p in out.splitlines()[0].split('","')]
    h = k32.OpenProcess(0x0410, False, int(rows[1]))
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def regions(h):
    addr, m = 0x10000, MBI()
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m), ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if m.State == 0x1000 and not (m.Protect & 0x101):
            yield base, size
        addr = base + size


def read(h, addr, size):
    buf = (ctypes.c_char * size)()
    got = ctypes.c_size_t()
    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
        return bytes(buf[:got.value])
    return None


def main():
    target = int(sys.argv[1], 16)
    tol = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x200
    align16 = (sys.argv[3] != "0") if len(sys.argv) > 3 else True
    h = open_proc()
    hits = []
    for lo, size in regions(h):
        for s in range(0, size, 8 << 20):
            clo = lo + s
            chi = min(lo + size, clo + (8 << 20))
            data = read(h, clo, chi - clo)
            if not data:
                continue
            for i in range(0, len(data) - 4, 4):
                v = struct.unpack_from("<I", data, i)[0]
                if v < target or v > target + tol:
                    continue
                if align16 and (v & 0xF):
                    continue
                hits.append((clo + i, v))
    print("命中 %d 处（目标 %08X ±%X）" % (len(hits), target, tol))
    for where, v in hits[:20]:
        idx = (v - target) // 16 if align16 else 0
        print("  dword@%08X = %08X   (目标+%d 条)" % (where, v, idx))


main()
