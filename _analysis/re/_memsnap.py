"""_memsnap.py — 整进程内存快照 / 差分（找"改了设置就变"的字段）。

    python _memsnap.py save <tag>
    python _memsnap.py diff <tagA> <tagB> [minval] [maxval]
"""
import ctypes
import os
import pickle
import subprocess
import sys
from ctypes import wintypes as w

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
HERE = os.path.dirname(os.path.abspath(__file__))


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", w.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", w.DWORD), ("Protect", w.DWORD), ("Type", w.DWORD)]


def open_proc(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    pid = int([p.strip('"') for p in out.splitlines()[0].split('","')][1])
    h = k32.OpenProcess(0x0410, False, pid)   # QUERY_INFORMATION | VM_READ
    if not h:
        raise SystemExit("OpenProcess failed")
    return h, pid


def regions(h):
    addr, m = 0x10000, MBI()
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m), ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if m.State == 0x1000 and not (m.Protect & 0x101) and m.Type != 0x40000:  # 跳过 MEM_MAPPED
            yield base, size
        addr = base + size


def read(h, addr, size):
    buf = (ctypes.c_char * size)()
    got = ctypes.c_size_t()
    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
        return bytes(buf[:got.value])
    return None


def save(tag):
    h, pid = open_proc()
    blobs = {}
    total = 0
    for base, size in regions(h):
        if size > 64 * 1024 * 1024:
            continue
        d = read(h, base, size)
        if d:
            blobs[base] = d
            total += len(d)
    path = os.path.join(HERE, "_snap_%s.pkl" % tag)
    pickle.dump({"pid": pid, "blobs": blobs}, open(path, "wb"))
    print("saved %s  regions=%d  %.1f MB" % (path, len(blobs), total / 1e6))


def diff(ta, tb, lo=0, hi=3000):
    A = pickle.load(open(os.path.join(HERE, "_snap_%s.pkl" % ta), "rb"))["blobs"]
    B = pickle.load(open(os.path.join(HERE, "_snap_%s.pkl" % tb), "rb"))["blobs"]
    common = set(A) & set(B)
    print("A regions=%d B regions=%d common=%d" % (len(A), len(B), len(common)))
    hits = []
    for base in sorted(common):
        da, db = A[base], B[base]
        n = min(len(da), len(db))
        i = 0
        while i + 4 <= n:
            x = int.from_bytes(da[i:i + 4], "little", signed=True)
            y = int.from_bytes(db[i:i + 4], "little", signed=True)
            if x != y and lo <= x <= hi and lo <= y <= hi:
                hits.append((base + i, x, y))
            i += 4
    print("候选 dword 变化（%d..%d）：%d 处" % (lo, hi, len(hits)))
    for addr, x, y in hits[:80]:
        print("  %08X  %d -> %d  (delta %+d)" % (addr, x, y, y - x))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
    elif sys.argv[1] == "save":
        save(sys.argv[2])
    elif sys.argv[1] == "diff":
        lo = int(sys.argv[4]) if len(sys.argv) > 4 else 0
        hi = int(sys.argv[5]) if len(sys.argv) > 5 else 3000
        diff(sys.argv[2], sys.argv[3], lo, hi)
