"""_blid2.py — 一次性读出 CCommonBackLog 实例的"行号相关字段"+ 并行文本表 + id 表。

已确认（2026-12-11 实机）：
    [obj+0x1E0] = id 表基址，char[16]/行，首字节 0 = 这一行没有语音
    [obj+0x1F4] = 绘制/点击循环用的"锚点行号"：index = [0x1F4] - 3 + ebx (ebx=3..)
    [obj+0x1E4] / [obj+0x1EC] = 循环上限（取 min）
    [obj+0x1DC] = 并行文本池指针（cp932 文本）

用法：
    python _blid2.py             # 自动找实例
    python _blid2.py <实例地址>
"""
import ctypes
import struct
import subprocess
import sys
from ctypes import wintypes as w

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
VT_RVA = 0x189460
STRIDE = 16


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


def module_base(h, name="Bara_re.exe"):
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    mods = (ctypes.c_void_p * 1024)()
    need = w.DWORD()
    psapi.EnumProcessModules(h, mods, ctypes.sizeof(mods), ctypes.byref(need))
    buf = ctypes.create_unicode_buffer(260)
    for i in range(need.value // ctypes.sizeof(ctypes.c_void_p)):
        psapi.GetModuleBaseNameW(h, mods[i], buf, 260)
        if buf.value.lower() == name.lower():
            return mods[i]
    return None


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


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def cstr(b):
    z = b.find(b"\x00")
    return b[:z] if z >= 0 else b


def dec(b):
    try:
        return b.decode("cp932")
    except Exception:
        return b.hex()


def find_objs(h, base):
    needle = (base + VT_RVA).to_bytes(4, "little")
    out = []
    for lo, size in regions(h):
        for s in range(0, size, 8 << 20):
            clo = lo + s
            data = read(h, clo, min(lo + size, clo + (8 << 20)) - clo)
            if not data:
                continue
            i = data.find(needle)
            while i != -1:
                if i % 4 == 0:
                    out.append(clo + i)
                i = data.find(needle, i + 1)
    return out


def main():
    h = open_proc()
    base = module_base(h)
    objs = [int(sys.argv[1], 16)] if len(sys.argv) > 1 else find_objs(h, base)
    print("base=%08X  实例 %d 个: %s" % (base, len(objs), " ".join("%08X" % o for o in objs)))
    for obj in objs:
        d = read(h, obj, 0x520)
        if not d:
            continue
        idtab = u32(d, 0x1E0)
        if not (0x10000 <= idtab < 0x7FFF0000):
            print("\n=== %08X  +1E0=%08X 不是指针，跳过 ===" % (obj, idtab))
            continue
        print("\n=== 实例 %08X ===" % obj)
        for name, off in (("1D4", 0x1D4), ("1D8", 0x1D8), ("1DC", 0x1DC), ("1E0", 0x1E0),
                          ("1E4", 0x1E4), ("1E8", 0x1E8), ("1EC", 0x1EC), ("1F0", 0x1F0),
                          ("1F4", 0x1F4), ("1F8", 0x1F8), ("1FC", 0x1FC), ("200", 0x200),
                          ("204", 0x204), ("208", 0x208), ("20C", 0x20C), ("210", 0x210),
                          ("444", 0x444), ("448", 0x448), ("464", 0x464), ("468", 0x468),
                          ("46C", 0x46C), ("470", 0x470), ("474", 0x474), ("4A4", 0x4A4),
                          ("4F8", 0x4F8), ("508", 0x508), ("50C", 0x50C)):
            v = u32(d, off)
            print("  +%s = %08X (%d)" % (name, v, v if v < 0x80000000 else v - 0x100000000))

        # id 表：从 [0x1F4]-16 到 [0x1F4]+40 格
        anchor = u32(d, 0x1F4)
        lo = max(0, anchor - 16)
        print("\n  --- id 表 %08X  行 %d..%d ---" % (idtab, lo, anchor + 40))
        tab = read(h, idtab + lo * STRIDE, (anchor + 40 - lo + 1) * STRIDE)
        if tab:
            for k in range(anchor + 40 - lo + 1):
                e = tab[k * STRIDE:(k + 1) * STRIDE]
                if len(e) < STRIDE:
                    break
                s = cstr(e)
                mark = "*" if e[0] else " "
                print("   %s[%3d] %-16s %s" % (mark, lo + k, e.hex(), dec(s) if s else ""))

        # 并行文本池
        txtp = u32(d, 0x1DC)
        if 0x10000 <= txtp < 0x7FFF0000:
            print("\n  --- 文本池 @ %08X（前 0x200 字节）---" % txtp)
            tb = read(h, txtp, 0x200)
            if tb:
                for r in range(0, 0x200, 16):
                    c = tb[r:r + 16]
                    print("   +%03X %-47s %s" % (r, " ".join("%02X" % b for b in c), dec(c)))


main()
