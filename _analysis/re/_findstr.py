"""_findstr.py — 在 exe 里找 cp932/ascii 字符串并报文件 VA。

用法：
    python _findstr.py <exe> <字符串> [...]      # 自动判断 ascii / cp932
"""
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def parse(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt = pe + 24
    ib = struct.unpack_from("<I", data, opt + 28)[0]
    so = opt + struct.unpack_from("<H", data, pe + 20)[0]
    secs = []
    for i in range(nsec):
        o = so + i * 40
        name = data[o:o + 8].rstrip(b"\x00").decode("latin1")
        vs, va, rs, rp = struct.unpack_from("<IIII", data, o + 8)
        secs.append((name, va, vs, rp, rs))
    return data, ib, secs


def off2va(secs, ib, off):
    for name, va, vs, rp, rs in secs:
        if rp <= off < rp + max(vs, rs):
            return ib + va + (off - rp), name
    return None, None


def main():
    exe = sys.argv[1]
    terms = sys.argv[2:]
    data, ib, secs = parse(exe)
    for t in terms:
        for enc in ("ascii", "cp932"):
            try:
                needle = t.encode(enc)
            except Exception:
                continue
            i = data.find(needle)
            n = 0
            while i != -1 and n < 6:
                va, sec = off2va(secs, ib, i)
                print("%-22s %-6s %s@%08X" % (t, enc, sec, va or 0))
                n += 1
                i = data.find(needle, i + 1)
            if n:
                break


main()
