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
cfg = u32(cg + 0x364)
print("CGame=%08X cfg=%08X" % (cg, cfg))
if cfg:
    for off in (0xCC, 0xE8, 0xF4, 0xF8, 0xFC, 0x100, 0x104, 0x108, 0x10C,
                0x118, 0x120, 0x274, 0x278, 0x27C, 0x280, 0x284, 0x288,
                0x28C, 0x290, 0x294, 0x298, 0x374, 0x378, 0x37C, 0x434,
                0x438, 0x43C, 0x440, 0x444, 0x538, 0x554, 0x558, 0x55C,
                0x560, 0x564, 0x22BE8, 0x22BEC, 0x22BF4, 0x22C04):
        print("  +0x%05X = %s" % (off, u32(cfg + off)))
