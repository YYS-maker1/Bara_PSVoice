import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe","rb").read()
BASE = 0x400000
# .rdata: VA 0x162000 raw 0x160800 ; .data: VA 0x1a4000 raw 0x1a2400
def va2off(va):
    for va_s, off_s, size in ((0x162000,0x160800,0x41c00),(0x1a4000,0x1a2400,0x9c00)):
        if va_s <= va < va_s+size+0x200:
            return off_s + (va-va_s)
    return None
def show(va, n=64):
    off = va2off(va)
    print(f"{va:#010x}: {b[off:off+n]!r}")
show(0x5AA61C, 32)
show(0x5AA630, 32)
show(0x568CDC, 16)
