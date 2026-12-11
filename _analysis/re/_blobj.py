"""_blobj.py — 用 RTTI 找 CCommonBackLog / CCommonPrintMessage 的实例，dump 对象方便找记录数组。

已知（PROGRESS 2026-12-08）：
    CCommonBackLog       vftable RVA 0x589460
    CCommonPrintMessage  vftable RVA 0x588540
对象第一个 dword 就是 vtable 指针 → 全内存扫这个值就能找到实例。

用法：
    python _blobj.py 589460 [实例内 dump 字节数(hex, 默认 200)]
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
    return h, int(rows[1])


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


def module_base(h, name="Bara_re.exe"):
    import ctypes.wintypes as ww
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    mods = (ctypes.c_void_p * 1024)()
    need = ww.DWORD()
    psapi.EnumProcessModules(h, mods, ctypes.sizeof(mods), ctypes.byref(need))
    n = need.value // ctypes.sizeof(ctypes.c_void_p)
    buf = ctypes.create_unicode_buffer(260)
    for i in range(n):
        psapi.GetModuleBaseNameW(h, mods[i], buf, 260)
        if buf.value.lower() == name.lower():
            return mods[i]
    return None


def dump(data, base):
    for off in range(0, len(data), 16):
        chunk = data[off:off + 16]
        hexs = " ".join("%02X" % b for b in chunk)
        txt = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        dw = " ".join("%08X" % int.from_bytes(chunk[i:i + 4], "little")
                      for i in range(0, len(chunk) - 3, 4))
        print("  %08X  %-47s  %-39s  %s" % (base + off, hexs, dw, txt))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    rva = int(sys.argv[1], 16)
    show = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x200
    h, pid = open_proc()
    base = module_base(h)
    vt = base + rva
    print("pid=%d base=%08X vtable=%08X" % (pid, base, vt))
    needle = vt.to_bytes(4, "little")
    hits = []
    for lo, size in regions(h):
        for s in range(0, size, 8 << 20):
            clo = lo + s
            chi = min(lo + size, clo + (8 << 20))
            data = read(h, clo, chi - clo)
            if not data:
                continue
            i = data.find(needle)
            while i != -1:
                if i % 4 == 0:
                    hits.append(clo + i)
                i = data.find(needle, i + 1)
    print("实例候选：%d 个" % len(hits))
    for a in hits[:12]:
        d = read(h, a, show)
        print("\n=== 实例 @ %08X ===" % a)
        if d:
            dump(d, a)


main()
