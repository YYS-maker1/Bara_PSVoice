# -*- coding: utf-8 -*-
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(
        ["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
        text=True, encoding="mbcs", errors="replace")
    return int(out.splitlines()[0].split('","')[1])


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", wt.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


h = k32.OpenProcess(0x0410, False, pid_of())
addr, m = 0x10000, MBI()
n = 0
while addr < 0x7FFF0000:
    if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m), ctypes.sizeof(m)):
        break
    base, size = m.BaseAddress, m.RegionSize
    if size == 0:
        break
    if m.State == 0x1000 and not (m.Protect & 0x101) and size <= 64 * 1024 * 1024:
        buf = (ctypes.c_char * size)()
        got = ctypes.c_size_t()
        if k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got)):
            d = bytes(buf[:got.value])
            for off in range(0, len(d) - 0x380, 4):
                v = struct.unpack_from("<5I", d, off + 0x288)
                if not all(v[i + 1] == v[i] + 1 for i in range(4)):
                    continue
                if struct.unpack_from("<3I", d, off + 0x374) != (1, 0, 1):
                    continue
                fields = {}
                for fo in (0x274, 0x278, 0x27C, 0x280, 0x284, 0x288, 0x28C,
                           0x290, 0x294, 0x298, 0x374, 0x378, 0x37C, 0x434,
                           0x438, 0x43C, 0x440, 0x444, 0x538, 0x554, 0x558,
                           0x55C, 0x560, 0x564):
                    fields[fo] = struct.unpack_from("<I", d, off + fo)[0]
                print("OBJ %08X %s" % (base + off, " ".join(
                    "%03X=%s" % (k, val) for k, val in fields.items())), flush=True)
                n += 1
    addr = base + size
print("total", n)
