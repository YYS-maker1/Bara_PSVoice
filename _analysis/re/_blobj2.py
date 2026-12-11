"""_blobj2.py — 挖 CCommonBackLog 实例里那张"每行 16 字节的 voice id 表"。

背景（静态逆向 2026-12-11）：
    0x498E0D  cmp edx,-1 / je ret          ; 没选中行
    0x498E12  shl edx,4                    ; 行号 * 16
    0x498E15  add edx,[esi+0x1E0]          ; 行号 → 这一行的 id 槽
    0x498E1B  cmp byte [edx],0 / je ret     ; 首字节 0 = 没有语音
    0x498E20  push edx / call [CGame+0x104]; → PlayVoice(CGame, id槽)

用法：
    python _blobj2.py            # 找实例，dump 0x1C0..0x230 与 id 表
    python _blobj2.py <实例地址(hex)>   # 指定实例
"""
import ctypes
import struct
import sys
import subprocess
from ctypes import wintypes as w

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
VT_RVA = 0x189460          # CCommonBackLog vftable 的 RVA（文件 VA 0x589460 - 0x400000）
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
    n = need.value // ctypes.sizeof(ctypes.c_void_p)
    buf = ctypes.create_unicode_buffer(260)
    for i in range(n):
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


def main():
    h = open_proc()
    base = module_base(h)
    vt = base + VT_RVA
    print("base=%08X  vftable=%08X" % (base, vt))
    needle = vt.to_bytes(4, "little")

    found = []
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
                    found.append(clo + i)
                i = data.find(needle, i + 1)
    print("实例：%d 个" % len(found))
    for obj in found[:4]:
        d = read(h, obj, 0x240)
        if not d:
            continue
        print("\n=== 实例 %08X ===" % obj)
        for off in range(0x1C0, 0x238, 4):
            v = u32(d, off)
            tag = ""
            if 0x10000 <= v < 0x7FFF0000:
                t = read(h, v, 16)
                if t:
                    tag = " -> " + t[:15].hex()
                    asc = "".join(chr(c) if 32 <= c < 127 else "." for c in t[:15])
                    tag += "  '%s'" % asc
            print("  +%03X = %08X%s" % (off, v, tag))

        idtab = u32(d, 0x1E0)
        print("\n  --- id 表 @ %08X（0x%X 字节/条）---" % (idtab, STRIDE))
        if 0x10000 <= idtab < 0x7FFF0000:
            tab = read(h, idtab, STRIDE * 24)
            if tab:
                for k in range(24):
                    e = tab[k * STRIDE:(k + 1) * STRIDE]
                    asc = "".join(chr(c) if 32 <= c < 127 else "." for c in e)
                    print("   [%2d] %-16s  %s" % (k, e.hex(), asc))


main()
