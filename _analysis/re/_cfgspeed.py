# -*- coding: utf-8 -*-
"""Find the config object and read autoSpeed/initAutoSpeed fields."""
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


def main():
    h = k32.OpenProcess(0x0410, False, pid_of())
    addr, m = 0x10000, MBI()
    hits = []
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m), ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if m.State == 0x1000 and not (m.Protect & 0x101) and m.Type != 0x40000 and size <= 8 * 1024 * 1024:
            buf = (ctypes.c_char * size)()
            got = ctypes.c_size_t()
            if k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got)):
                d = bytes(buf[:got.value])
                for off in range(0, len(d) - 0x380, 4):
                    vals = struct.unpack_from("<6I", d, off + 0x274)
                    if vals == (0, 1, 2, 3, 4, 0):
                        vals2 = struct.unpack_from("<6I", d, off + 0x288)
                        v374 = struct.unpack_from("<3I", d, off + 0x374)
                        if vals2[:5] == (0, 1, 2, 3, 4) and v374 == (1, 0, 1):
                            hits.append((base + off, vals, vals2, v374))
                            # read more
                            fields = {}
                            for fo in (0x274, 0x288, 0x374, 0x378, 0x37C,
                                       0x434, 0x438, 0x43C, 0x440, 0x444, 0x538,
                                       0x554, 0x558, 0x55C, 0x560, 0x564):
                                fields[fo] = struct.unpack_from("<I", d, off + fo)[0]
                            print("HIT obj=%08X %s" % (base + off, " ".join(
                                "%03X=%s" % (k, v) for k, v in fields.items())), flush=True)
        addr = base + size
    print("hits", len(hits), flush=True)


main()
