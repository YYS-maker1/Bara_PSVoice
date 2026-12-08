import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
words = struct.unpack("<I", B[:4])[0]
W = struct.unpack("<%dI" % words, B[4:4+words*4])
print("字数", len(W))
for r in range(3):
    sub = W[r::3]
    small = sum(1 for v in sub if v < 64)
    mid = sum(1 for v in sub if 64 <= v < 3000)
    big = sum(1 for v in sub if v >= 3000)
    print(f"余数 {r}: n={len(sub)}  <64: {small*100/len(sub):5.1f}%  64..2999: {mid*100/len(sub):5.1f}%  >=3000: {big*100/len(sub):5.1f}%")
print()
# 尾部区段（起点 680848）
T = struct.unpack("<%dI" % ((686728-680848)//4), B[680848:686728])
print("尾部字数", len(T), " mod3 =", len(T) % 3)
for r in range(3):
    sub = T[r::3]
    small = sum(1 for v in sub if v < 64)
    print(f"  尾 余数 {r}: n={len(sub)} <64: {small*100/len(sub):5.1f}%")
