"""_menu.py — 找系统菜单（MENU）的字符串、项表、以及"自動字幕送り"的处理函数。

思路：菜单项的文字在 exe 里是 cp932 字符串；项表里会有指向它的 dword；
表项通常还含"快捷键字符"和"处理函数指针"；处理函数里会翻转自动模式那个全局。

用法：
    python _menu.py str                 # 列菜单相关字符串的 VA
    python _menu.py xref <VA>           # 谁引用这个 VA（.text/.data 里的 dword）
    python _menu.py tbl <VA>            # 把该 VA 附近当菜单项表 dump
    python _menu.py dis <VA> [n]        # 从 VA 反汇编
"""
import struct
import sys

from capstone import Cs, CS_ARCH_X86, CS_MODE_32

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


def sect_of_off(off):
    for name, va, vsz, ro, rsz in SECS:
        if ro <= off < ro + rsz:
            return name
    return "?"


def find_all(pat):
    out, p = [], 0
    while True:
        p = B.find(pat, p)
        if p < 0:
            return out
        out.append(p)
        p += 1


def xrefs(va):
    pat = struct.pack("<I", va)
    return [p for p in find_all(pat)]


md = Cs(CS_ARCH_X86, CS_MODE_32)


def dis(va, n=40):
    off = va2off(va)
    if off is None:
        print("  (VA 不在已知节里)")
        return
    for ins in md.disasm(B[off:off + 16 * n], va):
        print("  %08X  %-22s %s %s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
        n -= 1
        if n <= 0:
            break


def cmd_str():
    for s in ["自動字幕送り", "ゲエムに戻る", "字幕飛ばし", "ウィンドウ消去",
              "回想", "書込", "読込", "環境設定"]:
        cp = s.encode("cp932")
        for off in find_all(cp):
            print("%-14s off=%06X va=%08X sec=%s" % (s, off, off2va(off), sect_of_off(off)))


def cmd_xref(va):
    va = int(va, 16)
    hits = xrefs(va)
    print("引用 %08X 的 dword：%d 处" % (va, len(hits)))
    for p in hits:
        print("  off=%06X va=%08X sec=%s" % (p, off2va(p), sect_of_off(p)))


def cmd_tbl(va):
    """按菜单项结构 dump：每项假定 16 字节 {char* text, int k1, int k2, fn/idx}"""
    va = int(va, 16)
    for stride in (8, 12, 16, 20):
        print("=== 假定项大小 %d ===" % stride)
        for k in range(10):
            o = va2off(va + k * stride)
            if o is None:
                break
            raw = B[o:o + stride]
            vals = [int.from_bytes(raw[i:i + 4], "little") for i in range(0, stride - 3, 4)]
            desc = []
            for v in vals:
                t = ""
                if 0x400000 <= v < 0x500000:
                    oo = va2off(v)
                    if oo is not None:
                        s = B[oo:oo + 24].split(b"\0")[0]
                        try:
                            t = s.decode("cp932")
                        except Exception:
                            t = s.hex()
                    desc.append("ptr→%r" % t if t else "va=%08X" % v)
                else:
                    desc.append("%d" % v)
            print("  +%02X %s | %s" % (k * stride, raw.hex(), "  ".join(desc)))


def cmd_dis(va):
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    dis(int(va, 16), n)


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "str":
        cmd_str()
    elif c == "xref":
        cmd_xref(sys.argv[2])
    elif c == "tbl":
        cmd_tbl(sys.argv[2])
    elif c == "dis":
        cmd_dis(sys.argv[2])
