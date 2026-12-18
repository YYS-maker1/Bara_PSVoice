# -*- coding: utf-8 -*-
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
EXE_CGAME_RVA = 0x1AE554
SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0
STEP = float(sys.argv[2]) if len(sys.argv) > 2 else 0.2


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
print("base=%08X CGame=%08X Scene=%08X" % (base, cg, so), flush=True)
t0 = time.time()
while time.time() - t0 < SECONDS:
    vals = [u32(so + o) for o in (0x10604, 0x1067C, 0x10788, 0x1078C, 0x10810, 0x10814)]
    print("%.3f %s" % (time.time() - t0, " ".join(str(v) for v in vals)), flush=True)
    time.sleep(STEP)
