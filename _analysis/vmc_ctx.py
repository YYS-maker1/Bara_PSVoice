import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
W = struct.unpack("<%dI" % ((686728 - 4) // 4), B[4:686728])
for target in (2448, 2400, 2000, 1500, 1000, 500, 100):
    idxs = [i for i, v in enumerate(W) if v == target]
    print("=" * 70)
    print(f"值 {target} 出现 {len(idxs)} 次，位置(字索引) {idxs[:6]}")
    for i in idxs[:2]:
        s = max(0, i - 10); e = min(len(W), i + 8)
        print(f"  字[{i}] 文件偏移 {4+i*4:#08x}")
        print("   " + " ".join(f"{W[k]:>6d}" for k in range(s, e)))
        print("   " + " ".join(f"{'^' if k == i else '':>6s}" for k in range(s, e)))
