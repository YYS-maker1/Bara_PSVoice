"""dmpstack.py — 从 minidump 里扫线程栈，找出落在各模块内的返回地址。

WER 的 minidump 一般带线程栈内存（MemoryList / Memory64List），
没有符号也能看出"崩的时候栈上有谁"，足够定位是哪个模块炸的。

用法: python dmpstack.py <file.dmp> [线程id]
"""
import struct
import sys


def read_streams(d):
    sig, ver, n, dirrva = struct.unpack_from("<IIII", d, 0)
    st = {}
    for i in range(n):
        t, size, rva = struct.unpack_from("<III", d, dirrva + i * 12)
        st.setdefault(t, []).append((size, rva))
    return st


def modules(d, st):
    out = []
    if 4 not in st:
        return out
    size, rva = st[4][0]
    n = struct.unpack_from("<I", d, rva)[0]
    for i in range(n):
        base = rva + 4 + i * 108
        b, sz, _c, _t, nrva = struct.unpack_from("<QIIII", d, base)
        ln = struct.unpack_from("<I", d, nrva)[0]
        name = d[nrva + 4:nrva + 4 + ln].decode("utf-16-le", "replace")
        out.append((b, b + sz, name))
    return out


def mem_ranges(d, st):
    """返回 [(起址, 长度, 文件偏移)]"""
    out = []
    # 5 = MemoryList (32 位)
    if 5 in st:
        size, rva = st[5][0]
        n = struct.unpack_from("<I", d, rva)[0]
        for i in range(n):
            b = rva + 4 + i * 16
            start, msize, mrva = struct.unpack_from("<QII", d, b)
            out.append((start, msize, mrva))
    # 9 = Memory64List
    if 9 in st:
        size, rva = st[9][0]
        n, base_rva = struct.unpack_from("<QQ", d, rva)
        off = base_rva
        for i in range(n):
            b = rva + 16 + i * 16
            start, msize = struct.unpack_from("<QQ", d, b)
            out.append((start, msize, off))
            off += msize
    return out


def main():
    path = sys.argv[1]
    d = open(path, "rb").read()
    st = read_streams(d)
    mods = modules(d, st)
    mems = mem_ranges(d, st)
    print("模块 %d 个，内存段 %d 段" % (len(mods), len(mems)))

    def where(addr):
        for lo, hi, name in mods:
            if lo <= addr < hi:
                return "%s+0x%X" % (name.split("\\")[-1], addr - lo)
        return None

    # 异常点
    if 6 in st:
        rva = st[6][0][1]
        code, flags, recp, addr, nparam, _ = struct.unpack_from("<IIQQII", d, rva + 8)
        ctx_size, ctx_rva = struct.unpack_from("<II", d, rva + 8 + 152)
        esp = struct.unpack_from("<I", d, ctx_rva + 0xC4)[0]
        eip = struct.unpack_from("<I", d, ctx_rva + 0xB8)[0]
        print("异常 0x%08X @ 0x%08X  %s" % (code, addr, where(addr) or "(无模块)"))
        print("EIP=0x%08X %s ; ESP=0x%08X" % (eip, where(eip) or "(无模块)", esp))

    # 找包含 ESP 的内存段，往上扫
    seg = None
    for start, size, off in mems:
        if start <= (esp if 6 in st else 0) < start + size:
            seg = (start, size, off)
            break
    if not seg:
        print("（这个 dump 没带栈内存）")
        return 0
    start, size, off = seg
    base = esp
    depth = min(0x400, start + size - base)
    print("\n栈回溯（ESP → 上）：")
    seen = 0
    for i in range(0, depth, 4):
        v = struct.unpack_from("<I", d, off + (base - start) + i)[0]
        w = where(v)
        if w:
            print("  +0x%03X  %08X  %s" % (i, v, w))
            seen += 1
            if seen >= 40:
                break
    return 0


if __name__ == "__main__":
    sys.exit(main())
