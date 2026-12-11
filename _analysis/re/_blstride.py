"""_blstride.py — 用"两句相邻台词"反推履历记录的**步长**。

思路：记录里两条相邻台词的文本位置相差正好一个步长 S，所以
     找到 text1 后看 text1+S 处是不是 text2。S 未知 → 逐个试常见的 S。

用法：
    python _blstride.py <种子文件.txt> [步长列表,如 40,50,80,A0,100]
种子文件：第一行锚句，第二行要求落在 +S 处（都是 UTF-8 片段）。
"""
import ctypes
import sys
from ctypes import wintypes as w

k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", w.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", w.DWORD), ("Protect", w.DWORD), ("Type", w.DWORD)]


def open_proc(name="Bara_re.exe"):
    import subprocess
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
    if len(sys.argv) < 2:
        print(__doc__)
        return
    seed = [l.strip() for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
    strides = [int(x, 16) for x in (sys.argv[2].split(",") if len(sys.argv) > 2
                                    else "40,48,50,60,80,A0,C0,100,140,180,1A0,200,400".split(","))]
    a = seed[0].encode("cp932")
    b = seed[1].encode("cp932") if len(seed) > 1 else None
    print("锚=%s  下一句=%s  试步长=%s" % (seed[0], seed[1] if b else "-",
                                       ",".join("%X" % s for s in strides)))
    h = open_proc()
    hits = {s: [] for s in strides}
    for base, size in regions(h):
        for off in range(0, size, 8 << 20):
            clo = base + off
            chi = min(base + size, clo + (8 << 20))
            data = read(h, clo, chi - clo)
            if not data:
                continue
            i = data.find(a)
            while i != -1:
                for s in strides:
                    if b is None:
                        continue
                    at = i + s
                    if at + len(b) <= len(data) and data[at:at + len(b)] == b:
                        hits[s].append(clo + i)
                i = data.find(a, i + 1)
    for s in strides:
        print("  步长 %4X：%d 处 %s" % (s, len(hits[s]),
                                     " ".join("%08X" % x for x in hits[s][:6])))


main()
