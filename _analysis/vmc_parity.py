import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
words = struct.unpack("<I", B[:4])[0]
W = struct.unpack("<%dI" % words, B[4:4+words*4])
print("总字数", len(W), "(奇数)" if len(W) % 2 else "(偶数)")
print(f"{'值':>6} {'出现':>6} {'偶位%':>7} {'奇位%':>7}")
for v in (0, 1, 2, 3, 4, 5, 7, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19, 20, 38):
    p = [i for i, x in enumerate(W) if x == v]
    if not p:
        continue
    even = sum(1 for i in p if i % 2 == 0) * 100.0 / len(p)
    print(f"{v:>6} {len(p):>6} {even:>6.1f}% {100-even:>6.1f}%")
