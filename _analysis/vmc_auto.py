import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
W = struct.unpack("<%dI" % ((686728 - 4) // 4), B[4:686728])
tail = W[169900:]
print("尾部字数", len(tail))
print("=== 自相关（相等率 %），步长 1..48 ===")
for s in range(1, 49):
    eq = sum(1 for i in range(len(tail) - s) if tail[i] == tail[i+s]) / (len(tail) - s)
    eq2 = sum(1 for i in range(len(W) - s) if W[i] == W[i+s]) / (len(W) - s)
    print(f"  s={s:2d}  尾部 {eq*100:5.1f}%   全段 {eq2*100:5.1f}%")
