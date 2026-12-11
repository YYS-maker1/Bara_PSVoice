"""_reginfo.py — 看某个运行地址落在什么类型的内存区域里（查"为什么扫不到对象"）。

用法：
    python _reginfo.py <地址(hex)> [地址2 ...]
"""
import ctypes
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_uint64), ("AllocationBase", ctypes.c_uint64),
                ("AllocationProtect", ctypes.c_uint32), ("RegionSize", ctypes.c_uint64),
                ("State", ctypes.c_uint32), ("Protect", ctypes.c_uint32),
                ("Type", ctypes.c_uint32)]


def main():
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH",
                                   "/FI", "IMAGENAME eq Bara_re.exe"],
                                  text=True, encoding="mbcs", errors="replace")
    pid = int([p.strip('"') for p in out.splitlines()[0].split('","')][1])
    h = k32.OpenProcess(0x0410, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")
    for a in sys.argv[1:]:
        addr = int(a, 16)
        m = MBI()
        ok = k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m), ctypes.sizeof(m))
        if not ok:
            print("@%08X 查询失败" % addr)
            continue
        print("@%08X base=%08X size=%X state=%X protect=%X type=%X" %
              (addr, m.BaseAddress, m.RegionSize, m.State, m.Protect, m.Type))


main()
