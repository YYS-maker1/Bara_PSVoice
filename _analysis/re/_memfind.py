"""_memfind.py — 在运行中的 Bara_re.exe 里搜字节串，并把"谁指向它"一起找出来。

用法：
    python _memfind.py cp932 自動字幕送り
    python _memfind.py hex 8E A9 93 AE
    python _memfind.py ptr <地址hex> [范围字节]     # 找 dword == 地址 的地方
"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc():
    h = k32.OpenProcess(0x0418, False, pid_of())   # QUERY|VM_READ|VM_OPERATION
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def regions(h, maxsize=64 * 1024 * 1024):
    addr, m = 0x10000, MBI()
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m),
                                  ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if m.State == 0x1000 and not (m.Protect & 0x101) and size <= maxsize:
            yield base, size, m
        addr = base + size


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return bytes(buf[:got.value])


def find_bytes(h, needle):
    hits = []
    for base, size, m in regions(h):
        d = rd(h, base, size)
        if not d:
            continue
        p = d.find(needle)
        while p >= 0:
            hits.append((base + p, m.Type, m.Protect))
            p = d.find(needle, p + 1)
    return hits


def find_ptr(h, target):
    pat = target.to_bytes(4, "little")
    return find_bytes(h, pat)


def main():
    h = open_proc()
    mode = sys.argv[1]
    if mode == "cp932":
        needle = sys.argv[2].encode("cp932")
    elif mode == "hex":
        needle = bytes(int(x, 16) for x in sys.argv[2:])
    else:
        raise SystemExit("mode?")
    hits = find_bytes(h, needle)
    print("命中 %d 处：" % len(hits))
    for addr, typ, prot in hits[:40]:
        d = rd(h, addr - 16, 80)
        print("  %08X type=%X prot=%X  ctx=%r" % (addr, typ, prot,
                                                  d.replace(b"\0", b".")[:80]))
    print("--- 指向第一处的 dword ---")
    if hits:
        for paddr, typ, prot in find_ptr(h, hits[0][0])[:20]:
            print("  %08X type=%X prot=%X" % (paddr, typ, prot))


main()
