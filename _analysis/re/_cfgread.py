"""_cfgread.py — 读 CGame 里那批"配置字段"，看 autoIsVoice 之类到底是多少。

来源：配置加载器 0x00455FFD 附近 —— `lea esi,[edi+0x378]` + `push "autoIsVoice"`。
如果 `edi` 就是 CGame，那么 autoIsVoice 就在 CGame+0x378。

用法：python _analysis\\re\\_cfgread.py [写法: read|write <off> <val>]
"""
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
CGAME_RVA = 0x1AE554

FIELDS = [
    (0x374, "windowPercentIsVoice"),
    (0x378, "autoIsVoice"),
    (0x37C, "mainCaptureOk"),
    (0x434, "?(0x434)"),
    (0x438, "initAutoSpeed"),
    (0x43C, "?(0x43C)"),
    (0x538, "?(0x538)"),
    (0x554, "dontRightMove"),
    (0x558, "autoNextOn"),
    (0x55C, "?(0x55C)"),
    (0x560, "?(0x560)"),
    (0x564, "?(0x564)"),
]


def pid_of(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI",
                                   "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    return int([p.strip('"') for p in out.splitlines()[0].split('","')][1])


def open_proc(write=False):
    acc = 0x0438 if write else 0x0418
    h = k32.OpenProcess(acc, False, pid_of())
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def mod_base(h):
    arr = (ctypes.c_void_p * 8)()
    need = wt.DWORD(0)
    psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
    return arr[0]


def rd(h, addr, n):
    buf = (ctypes.c_char * n)()
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        return None
    return bytes(buf[:got.value])


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "read"
    h = open_proc(write=(mode == "write"))
    mb = mod_base(h)
    cg = int.from_bytes(rd(h, mb + CGAME_RVA, 4), "little")
    print("CGame = %08X" % cg)
    if mode == "read":
        for off, name in FIELDS:
            v = rd(h, cg + off, 4)
            print("  +0x%03X %-20s = %d" % (off, name, int.from_bytes(v, "little")))
    else:
        off = int(sys.argv[2], 0)
        val = int(sys.argv[3], 0)
        old = int.from_bytes(rd(h, cg + off, 4), "little")
        data = struct.pack("<I", val)
        got = ctypes.c_size_t()
        ok = k32.WriteProcessMemory(h, ctypes.c_void_p(cg + off), data, 4, ctypes.byref(got))
        new = int.from_bytes(rd(h, cg + off, 4), "little")
        print("write +0x%03X: %d -> %d  ok=%s" % (off, old, new, bool(ok)))


main()
