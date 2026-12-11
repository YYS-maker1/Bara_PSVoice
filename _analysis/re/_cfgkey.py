"""_cfgkey.py — 找 exe 里"配置键字符串 -> 运行期变量"的存放位置。

做法：在文件里找 dword == 该字符串 VA 的位置（配置表里就有一项），
然后把表项前后 dump 出来。

用法：
    python _cfgkey.py find <键名>[:<最高出现次数>]
    python _cfgkey.py dump <文件偏移hex> [字节数]
    python _cfgkey.py strs [关键字]
"""
import re
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
EXE = r"D:\Cyc Rose\Bara_re\Bara_re.exe"
IMAGEBASE = 0x400000
SECS = [
    (".text", 0x1000, 0x1603B3, 0x400, 0x160400),
    (".rdata", 0x162000, 0x41B58, 0x160800, 0x41C00),
    (".data", 0x1A4000, 0x75214, 0x1A2400, 0x9C00),
]
B = open(EXE, "rb").read()


def off2va(off):
    for name, va, vsz, ro, rsz in SECS:
        if ro <= off < ro + rsz:
            return IMAGEBASE + va + (off - ro)
    return None


def va2off(v):
    v -= IMAGEBASE
    for name, va, vsz, ro, rsz in SECS:
        if va <= v < va + vsz:
            return ro + (v - va)
    return None


def fmt_off(off):
    for name, va, vsz, ro, rsz in SECS:
        if ro <= off < ro + rsz:
            return "%s+%05X" % (name, off - ro)
    return "off=%X" % off


def name_va(key):
    p = B.find(key.encode() + b"\0")
    if p < 0:
        return None, None
    return p, off2va(p)


def find_refs(va):
    pat = struct.pack("<I", va)
    out, p = [], 0
    while True:
        p = B.find(pat, p)
        if p < 0:
            return out
        out.append(p)
        p += 1


def cmd_find(key):
    limit = 8
    if ":" in key:
        key, lim = key.split(":")
        limit = int(lim)
    p, va = name_va(key)
    if va is None:
        print("键名 %r 不在 exe 里" % key)
        return
    print("键 %r  字符串 off=%06X va=%08X" % (key, p, va))
    refs = find_refs(va)
    print("引用它的 dword：%d 处" % len(refs))
    for r in refs[:limit]:
        # 看它在 16 字节窗口里的左右邻居，猜表结构
        w0 = r - 16
        win = B[w0:r + 32]
        print("  ref %s (va=%08X)  窗口 %s" % (fmt_off(r), off2va(r), fmt_off(w0)))
        for i in range(0, len(win), 4):
            v = int.from_bytes(win[i:i + 4], "little")
            mark = " <<<" if w0 + i == r else ""
            s = ""
            oo = va2off(v) if 0x400000 <= v < 0x600000 else None
            if oo:
                raw = B[oo:oo + 32].split(b"\0")[0]
                if all(32 <= c < 127 for c in raw) and raw:
                    s = " %r" % raw.decode()
            print("     %s +%+3d: %08X%s%s" % (fmt_off(w0 + i), (w0 + i) - r, v, s, mark))


def cmd_dump(arg):
    off = int(arg, 16)
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 128
    for i in range(0, n, 16):
        c = B[off + i:off + i + 16]
        print("  %s  %-47s %s" % (fmt_off(off + i), " ".join("%02X" % x for x in c),
                                  "".join(chr(x) if 32 <= x < 127 else "." for x in c)))


def cmd_strs():
    kw = sys.argv[2] if len(sys.argv) > 2 else ""
    seen = set()
    for m in re.finditer(rb"[A-Za-z_][A-Za-z0-9_]{3,}", B):
        s = m.group().decode()
        if kw.lower() in s.lower() and s not in seen:
            seen.add(s)
            print("%s  %s" % (fmt_off(m.start()), s))


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "find":
        cmd_find(sys.argv[2])
    elif c == "dump":
        cmd_dump(sys.argv[2])
    elif c == "strs":
        cmd_strs()
