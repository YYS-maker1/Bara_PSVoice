import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
N = len(B)
BS = 4096
print("size", N, "blocks", (N + BS - 1)//BS)
print(f"{'off':>8} {'zero%':>6} {'hi%':>5} {'crlf':>5} {'ascii%':>6}  样例")
for off in range(0, N, BS):
    b = B[off:off+BS]
    z = b.count(0)/len(b)
    hi = sum(1 for c in b if c >= 0x80)/len(b)
    crlf = b.count(b"\x0d\x0a")
    asc = sum(1 for c in b if 32 <= c < 127)/len(b)
    sample = b[:32].hex(" ")
    if off < 40000 or off > 660000:
        print(f"{off:#08x} {z*100:6.1f} {hi*100:5.1f} {crlf:5d} {asc*100:6.1f}  {sample}")
