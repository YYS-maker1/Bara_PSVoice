import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
N = len(B)
U = struct.unpack("<%dI" % (N//4), B[:N//4*4])
c = collections.Counter(U)
print("u32 总数", len(U), " 不同值", len(c))
print("最常见 20:", c.most_common(20))
print("最大值", max(U), " 位置", U.index(max(U))*4)
print(">= 600000 的值:", [(hex(i*4), hex(v)) for i, v in enumerate(U) if v >= 600000][:20])
print(">= 400000 的值数:", sum(1 for v in U if v >= 400000))
print()
# 头部一段（前 128 个 u32）
print("前 128 个 u32:", U[:128])
print()
# 找单调递增段（可能是偏移表）
best = None
i = 0
while i < len(U)-1:
    j = i
    while j+1 < len(U) and 0 < U[j+1]-U[j] < 4096:
        j += 1
    if best is None or (j-i) > best[1]-best[0]:
        best = (i, j)
    i = j+1
print("最长递增段:", hex(best[0]*4), "-", hex(best[1]*4), "长度", best[1]-best[0], "首值", U[best[0]], "末值", U[best[1]])
