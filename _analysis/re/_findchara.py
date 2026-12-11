"""_findchara.py — 找一个"9 个值里只有一个偏低、其余接近 100"的角色音量数组。"""
import ctypes
import struct
import subprocess
import sys
from ctypes import wintypes as w

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", w.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", w.DWORD), ("Protect", w.DWORD), ("Type", w.DWORD)]


def proc(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    pid = int([p.strip('"') for p in out.splitlines()[0].split('","')][1])
    return k32.OpenProcess(0x0410, False, pid), pid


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
    h, pid = proc()
    print("pid", pid)
    hits = []
    for base, size in regions(h):
        if size > 16 * 1024 * 1024:
            continue
        blob = read(h, base, size)
        if not blob:
            continue
        n = len(blob) // 4
        # 滑窗：连续 8~12 个 55..105，其中恰好一个 <= 70，其余 >= 95
        i = 0
        while i < n:
            v = struct.unpack_from("<i", blob, i * 4)[0]
            if not (55 <= v <= 105):
                i += 1
                continue
            j = i
            while j < n:
                x = struct.unpack_from("<i", blob, j * 4)[0]
                if not (55 <= x <= 105):
                    break
                j += 1
            run = j - i
            if 8 <= run <= 14:
                vals = [struct.unpack_from("<i", blob, k * 4)[0] for k in range(i, j)]
                low = [k for k, x in enumerate(vals) if x <= 70]
                if len(low) == 1 and sum(1 for x in vals if x >= 95) >= run - 2:
                    hits.append((base + i * 4, vals, low[0]))
            i = max(i + 1, j)
    print("候选数组：%d 处" % len(hits))
    for addr, vals, low in hits[:25]:
        print("  %08X  低值在第 %d 个  %s" % (addr, low, vals))


main()
