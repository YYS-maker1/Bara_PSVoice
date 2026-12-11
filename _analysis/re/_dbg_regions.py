"""调试 _blrec 的扫描范围：打印进程、区域数、扫描字节数，并检查已知命中地址落在哪个区域。"""
import ctypes
from ctypes import wintypes as w

k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", w.DWORD), ("RegionSize", ctypes.c_uint64),
                ("State", w.DWORD), ("Protect", w.DWORD), ("Type", w.DWORD)]


def open_proc(name="Bara_re.exe"):
    import subprocess
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    rows = [p.strip('"') for p in out.splitlines()[0].split('","')]
    print("pid", rows[1])
    h = k32.OpenProcess(0x0410, False, int(rows[1]))
    if not h:
        raise SystemExit("OpenProcess failed %d" % ctypes.get_last_error())
    return h


def main():
    h = open_proc()
    print("sizeof(MBI) =", ctypes.sizeof(MBI))
    m = MBI()
    addr = 0x10000
    nreg = nscan = nbytes = 0
    targets = [0x1847ACFA, 0x1875E4EA, 0x1799978A]
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m), ctypes.sizeof(MBI)):
            print("VirtualQueryEx failed at %08X err=%d" % (addr, ctypes.get_last_error()))
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            print("zero size at %08X" % addr)
            break
        nreg += 1
        take = m.State == 0x1000 and not (m.Protect & 0x101)
        if take:
            nscan += 1
            nbytes += size
        for t in targets:
            if base <= t < base + size:
                print("target %08X -> region base=%08X size=%X state=%X protect=%X type=%X scan=%s"
                      % (t, base, size, m.State, m.Protect, m.Type, take))
        addr = base + size
    print("regions=%d scanned=%d bytes=%.1fMB" % (nreg, nscan, nbytes / 1e6))


main()
