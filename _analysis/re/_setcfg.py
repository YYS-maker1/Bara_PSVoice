# -*- coding: utf-8 -*-
"""Write the two slider indices directly (message speed @ cfg+0xCC, auto speed @ cfg+0x120)."""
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


h = k32.OpenProcess(0x0438, False, pid_of())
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


def w32(addr, val):
    data = struct.pack("<I", val)
    got = ctypes.c_size_t()
    ok = k32.WriteProcessMemory(h, ctypes.c_void_p(addr), data, 4, ctypes.byref(got))
    return bool(ok), u32(addr)


cg = u32(base + EXE_CGAME_RVA)
cfg = u32(cg + 0x364)
print("CGame=%08X cfg=%08X" % (cg, cfg))
if len(sys.argv) >= 3:
    msg = int(sys.argv[1])
    auto = int(sys.argv[2])
    print("write msg=%d -> %s" % (msg, w32(cfg + 0xCC, msg)))
    print("write auto=%d -> %s" % (auto, w32(cfg + 0x120, auto)))
else:
    print("msg=%s auto=%s" % (u32(cfg + 0xCC), u32(cfg + 0x120)))
