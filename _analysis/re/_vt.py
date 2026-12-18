# -*- coding: utf-8 -*-
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
EXE_CGAME_RVA = 0x1AE554


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(
        ["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
        text=True, encoding="mbcs", errors="replace")
    return int(out.splitlines()[0].split('","')[1])


h = k32.OpenProcess(0x0410, False, pid_of())
arr = (ctypes.c_void_p * 8)()
need = wt.DWORD(0)
psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
base = arr[0]


def rd(addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return bytes(buf[:got.value])


def u32(addr):
    b = rd(addr, 4)
    return struct.unpack("<I", b)[0] if b else None


cg = u32(base + EXE_CGAME_RVA)
so = u32(cg + 0x34)
print("base=%08X CGame=%08X Scene=%08X" % (base, cg, so))
vt = u32(cg)
print("CGame vt=%08X" % vt)
for off in (0x34, 0x44, 0x48, 0x50, 0x68, 0x6C, 0x74, 0x88, 0xB8, 0xBC, 0xC0,
            0xC8, 0xD8, 0xE0, 0xE4, 0xE8, 0xEC, 0xF0, 0x214, 0x34C, 0x354,
            0x3C0):
    f = u32(vt + off)
    print("vt+0x%03X = %08X (rva %08X)" % (off, f or 0, ((f or 0) - base) & 0xFFFFFFFF))
print("scene vt=%08X" % (u32(so) or 0))
