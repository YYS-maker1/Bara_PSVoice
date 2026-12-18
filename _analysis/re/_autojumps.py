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
SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0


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
print("CGame=%08X Scene=%08X" % (cg, so), flush=True)
off_list = (0x10604, 0x1067C, 0x10810, 0x10788, 0x1078C, 0x10790,
            0x10794, 0x10798, 0x107F4)
prev = None
t0 = time.time()
while time.time() - t0 < SECONDS:
    vals = [u32(so + o) for o in off_list]
    v2d4 = u32(cg + 0x2D4)
    v2d8 = u32(cg + 0x2D8)
    if prev is not None and vals[1] is not None and prev[1] is not None:
        if vals[1] - prev[1] > 400:
            print("JUMP t=%.3f vals=%s 2d4=%s 2d8=%s" % (
                time.time() - t0, vals, v2d4, v2d8), flush=True)
    prev = vals
    time.sleep(0.02)
