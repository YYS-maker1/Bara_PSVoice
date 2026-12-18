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
print("CGame=%08X Scene=%08X" % (cg, so))
d = rd(so + 0x10600, 0x200)
for i in range(0, 0x200, 4):
    v = struct.unpack_from("<I", d, i)[0]
    if v:
        print("+0x%05X = %d (0x%X)" % (0x10600 + i, v, v))
