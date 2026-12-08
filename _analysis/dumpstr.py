import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
b = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe","rb").read()
BASE = 0x400000
def rva(off):  # .rdata: VA 0x162000 -> raw 0x160800
    return off - 0x160800 + 0x162000
def dump(va, n=0x160):
    off = va - BASE - 0x162000 + 0x160800
    chunk = b[off:off+n]
    # split on NULs, show as cp932
    parts = chunk.split(b"\x00")
    print(f"--- strings at VA {va:#x} ---")
    cur = off
    for p in parts:
        if p:
            print(f"  {BASE+rva(cur):#010x}  {p.decode('cp932','replace')!r}")
        cur += len(p)+1
print("##### 语音路径模板区块 #####")
dump(0x58E0C0, 0x100)
print("##### 配置项区块 #####")
dump(0x57EF60, 0x180)
