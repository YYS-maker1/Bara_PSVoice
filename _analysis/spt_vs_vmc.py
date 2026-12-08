import sys, struct, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PC = open(r"D:\Cyc Rose\Bara_re\spt\0106.spt", "rb").read()
PS = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
for nm, B in (("PC 0106.spt", PC), ("PS2 0106.vmc", PS)):
    print("="*70)
    print(nm, "size", len(B))
    print(" head 48:", B[:48].hex(" "))
    print(" head u16 x16:", struct.unpack("<16H", B[:32]))
    # 文本位置
    jp = [i for i in range(len(B)-1) if 0x81 <= B[i] <= 0x84 and 0x40 <= B[i+1] <= 0xff]
    print(" 疑似 cp932 双字节起点数:", len(jp), " 首个:", hex(jp[0]) if jp else None, " 末个:", hex(jp[-1]) if jp else None)
    # 块布局
    BS = 65536
    print(" 块布局(zero%,hi%,crlf):")
    for off in range(0, len(B), BS):
        b = B[off:off+BS]
        z = b.count(0)/len(b); hi = sum(1 for c in b if c >= 0x80)/len(b); crlf = b.count(b"\x0d\x0a")
        print(f"   {off:#08x} z={z*100:5.1f} hi={hi*100:5.1f} crlf={crlf:4d}  {b[:24].hex(' ')}")
