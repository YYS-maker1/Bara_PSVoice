import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
W = struct.unpack("<%dI" % ((686728 - 4) // 4), B[4:686728])
print("代码字数:", len(W), "  池起点 686728")
c = collections.Counter(W)
print("小值分布 0..40:", [(v, c[v]) for v in range(41) if c[v]])
mid = [v for v in c if 41 <= v < 4000]
print("41..3999 出现过的不同值个数:", len(mid), " 最大:", max(mid) if mid else None)
hi = sorted([v for v in c if 2000 <= v < 4000])
print("2000..3999 的值(前 40):", hi[:40])
print("其中出现次数前 10:", sorted(((c[v], v) for v in hi), reverse=True)[:10])
big = [v for v in c if 4000 <= v < 100000]
print("4000..99999 不同值:", len(big), " 最常见:", sorted(((c[v], v) for v in big), reverse=True)[:10])
print("总量: 值<4000 的占比 %.1f%%" % (100.0*sum(v for k, v in c.items() if k < 4000)/len(W)))
