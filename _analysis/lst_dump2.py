import sys, struct, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
D = r"D:\Cyc Rose\Bara_re\_analysis\lst"
for f in sorted(os.listdir(D)):
    B = open(os.path.join(D, f), "rb").read()
    U = struct.unpack("<%dI" % (len(B)//4), B[:len(B)//4*4])
    print("=" * 78)
    print(f, "字节", len(B), "u32", len(U), "首值", U[0])
    for i in range(0, len(U), 8):
        row = U[i:i+8]
        print(f"  [{i:3d}] " + " ".join(f"{v:>10d}" for v in row))
