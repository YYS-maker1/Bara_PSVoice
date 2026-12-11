"""_bltxt.py — 验证"履历行文本表"：base=[obj+0x1DC]，步长 0x400，按绝对行号索引。

用法：
    python _bltxt.py <obj(hex)> <起始行> <结束行>
例：
    python _bltxt.py 18911AF8 120 152
"""
import ctypes
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


def open_proc(name="Bara_re.exe"):
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    rows = [p.strip('"') for p in out.splitlines()[0].split('","')]
    return k32.OpenProcess(0x0410, False, int(rows[1]))


def rd(h, a, n):
    b = (ctypes.c_char * n)()
    g = ctypes.c_size_t()
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(a), b, n, ctypes.byref(g)):
        return b""
    return bytes(b[:g.value])


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def main():
    h = open_proc()
    obj = int(sys.argv[1], 16)
    lo = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    hi = int(sys.argv[3]) if len(sys.argv) > 3 else 160
    d = rd(h, obj, 0x520)
    txtbase = u32(d, 0x1DC)
    idbase = u32(d, 0x1E0)
    anchor = u32(d, 0x1F4)
    print("obj=%08X 文本池=%08X id表=%08X 锚点行=%d" % (obj, txtbase, idbase, anchor))
    print("%4s %-10s %-46s %s" % ("行", "文本地址", "文本", "id槽"))
    for i in range(lo, hi + 1):
        raw = rd(h, txtbase + i * 0x400, 96)
        s = raw.split(b"\x00")[0]
        try:
            t = s.decode("cp932")
        except Exception:
            t = s.hex()
        idslot = rd(h, idbase + i * 16, 16)
        marks = "  <<< 可见" if anchor <= i < anchor + 15 else ""
        print("%4d %08X %-46s %s%s" % (i, txtbase + i * 0x400, t,
                                       idslot.hex(), marks))


main()
