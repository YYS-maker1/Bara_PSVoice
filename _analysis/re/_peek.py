"""_peek.py — dump 指定地址（可给多个），用来顺着指针看结构。

用法：
    python _peek.py <地址(hex)> [结构大小(hex)]
    python _peek.py 18731AB0+10:200    # 先从 +0x10 取 dword 再 dump 0x200 字节
    python _peek.py 18731AB0@         # 把该对象里 0x00-0x6C 的 dword 都当指针试读 0x80 字节
"""
import ctypes
import sys
from ctypes import wintypes as w

k32 = ctypes.WinDLL("kernel32", use_last_error=True)


def open_proc(name="Bara_re.exe"):
    import subprocess
    out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq %s" % name],
                                  text=True, encoding="mbcs", errors="replace")
    rows = [p.strip('"') for p in out.splitlines()[0].split('","')]
    h = k32.OpenProcess(0x0410, False, int(rows[1]))
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def read(h, addr, size):
    buf = (ctypes.c_char * size)()
    got = ctypes.c_size_t()
    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
        return bytes(buf[:got.value])
    return None


def dump(data, base):
    for off in range(0, len(data), 16):
        chunk = data[off:off + 16]
        hexs = " ".join("%02X" % b for b in chunk)
        txt = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        dw = " ".join("%08X" % int.from_bytes(chunk[i:i + 4], "little")
                      for i in range(0, len(chunk) - 3, 4))
        print("  %08X  %-47s  %-39s  %s" % (base + off, hexs, dw, txt))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    h = open_proc()
    spec = sys.argv[1]
    size = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x80

    if spec.endswith("@"):
        obj = int(spec[:-1], 16)
        d = read(h, obj, 0x70)
        print("对象 %08X 里的指针：" % obj)
        for off in range(0, 0x6C, 4):
            v = int.from_bytes(d[off:off + 4], "little") if d and off + 4 <= len(d) else 0
            mark = ""
            if 0x10000 <= v < 0x7FFF0000:
                t = read(h, v, 16)
                mark = " -> " + (t.hex() if t else "读不到")
            print("  +%02X = %08X%s" % (off, v, mark))
        return

    if ":" in spec:
        a, sz = spec.split(":")
        obj, off = a.split("+")
        d = read(h, int(obj, 16) + int(off, 16), 4)
        ptr = int.from_bytes(d, "little")
        print("*(%s+%s) = %08X" % (obj, off, ptr))
        t = read(h, ptr, int(sz, 16))
        if t:
            dump(t, ptr)
        else:
            print("读不到")
        return

    addr = int(spec, 16)
    d = read(h, addr, size)
    if d:
        dump(d, addr)
    else:
        print("读不到")


main()
