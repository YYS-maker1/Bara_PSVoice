"""直接测 ReadProcessMemory 在那几个已知地址上能不能读到（对比 memscan / blrec 的 read）。"""
import ctypes
import subprocess
from ctypes import wintypes as w

k32 = ctypes.WinDLL("kernel32", use_last_error=True)


def open_proc(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    rows = [p.strip('"') for p in out.splitlines()[0].split('","')]
    h = k32.OpenProcess(0x0410, False, int(rows[1]))
    return h, int(rows[1])


def read(h, addr, size):
    buf = (ctypes.c_char * size)()
    got = ctypes.c_size_t()
    ok = k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got))
    if not ok:
        print("   read FAIL err=%d size=%d" % (ctypes.get_last_error(), size))
        return None
    return bytes(buf[:got.value])


h, pid = open_proc()
print("pid", pid, "handle", h)
for addr in (0x1799978A - 8, 0x1847ACFA - 8, 0x1875E4EA - 8, 0x10000, 0x00400000):
    d = read(h, addr, 32)
    print("%08X -> %s" % (addr, d.hex() if d else "None"))
