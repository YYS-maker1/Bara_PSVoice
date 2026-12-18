# -*- coding: utf-8 -*-
"""_autofields.py — read the engine's auto-mode fields from the running game."""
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


def main():
    h = k32.OpenProcess(0x0410, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess failed")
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
    print("base=%08X CGame=%08X" % (base, cg or 0))
    if not cg:
        return
    so = u32(cg + 0x34)
    print("SceneObj=%08X" % (so or 0))
    for off in (0x10604, 0x1067C, 0x10784, 0x10788, 0x1078C, 0x10810, 0x10814,
                0x108E0, 0x107F4):
        print("  +0x%05X = %s" % (off, u32(so + off) if so else "?"))


main()
