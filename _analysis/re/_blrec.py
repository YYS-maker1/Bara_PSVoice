"""_blrec.py — 在运行中的 Bara_re.exe 里找**履历（追憶）记录数组**。

线索：记录固定 0xA0=160 字节一条、台词以 cp932 内联存放。
所以"某条台词（块内偏移 X）后面隔 0xA0 字节就是下一条台词（同一偏移 X）"——
按这个特征把数组挖出来。台词从 UTF-8 的种子文件读（避免命令行传日文被转码搞坏）。

用法：
    python _blrec.py <种子文件.txt> [每处打印的字节数(hex, 默认 2A0)]
种子文件：每行一句台词片段（UTF-8），第一行当锚，后面每行要求落在 +0xA0 处。
"""
import ctypes
import sys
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
    h = k32.OpenProcess(0x0410, False, int(rows[1]))
    if not h:
        raise SystemExit("OpenProcess failed")
    return h


def regions(h):
    addr, m = 0x10000, MBI()
    while addr < 0x7FFF0000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(m), ctypes.sizeof(m)):
            break
        base, size = m.BaseAddress, m.RegionSize
        if size == 0:
            break
        if m.State == 0x1000 and not (m.Protect & 0x101):
            yield base, size
        addr = base + size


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
        print("  %08X  %-47s  %s" % (base + off, hexs, txt))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    seed = [l.strip() for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
    show = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x2A0
    nd = [s.encode("cp932") for s in seed]
    print("needles: %d 句" % len(nd))
    h = open_proc()
    total = 0
    nreg = nbytes = 0
    for base, size in regions(h):
        nreg += 1
        CH = 8 << 20
        for s in range(0, size, CH):
            clo, chi = base + s, min(base + size, base + s + CH)
            data = read(h, clo, chi - clo)
            if not data:
                continue
            nbytes += len(data)
            i = data.find(nd[0])
            while i != -1:
                ok = True
                for k, needle in enumerate(nd[1:], 1):
                    at = i + 0xA0 * k
                    if at + len(needle) > len(data) or data[at:at + len(needle)] != needle:
                        ok = False
                        break
                if ok or len(nd) == 1:
                    total += 1
                    hit = clo + i
                    print("\n=== 候选 #%d：锚在 %08X，按 0xA0 对齐块基址 %08X（区域 %08X 起）"
                          % (total, hit, hit - (hit % 0xA0), clo))
                    if len(nd) == 1:
                        s0 = max(0, i - show // 2)
                        e0 = min(len(data), i + show // 2)
                    else:
                        s0 = max(0, i - 0x20)
                        e0 = min(len(data), i + 0xA0 * len(nd) + 0x40)
                    dump(data[s0:e0], clo + s0)
                i = data.find(nd[0], i + 1)
    print("\n候选数：%d（扫了 %d 个区域 / %.1f MB）" % (total, nreg, nbytes / 1e6))


main()
