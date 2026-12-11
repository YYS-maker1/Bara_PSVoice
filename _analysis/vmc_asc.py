import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
W = struct.unpack("<%dI" % ((686728 - 4) // 4), B[4:686728])
pos = {}
for i, v in enumerate(W):
    if 100 <= v < 5000:
        pos.setdefault(v, []).append(i)
# 找最长相邻 +1 序列
best = (0, 0, 0)
v = 1
while v < 5000:
    if v in pos and (v+1) in pos:
        # 尝试延伸：pos 中的位置也要相邻
        for p0 in pos[v]:
            k = v; p = p0
            while (k+1) in pos and (p+1) in pos and (p+1) in pos[k+1]:
                k += 1; p += 1
            if k - v > best[2] - best[0]:
                best = (v, p, k)
    v += 1
print("最长相邻递增序列: 值", best[0], "->", best[2], " 长度", best[2]-best[0]+1, " 结束字索引", best[1])
if best[2] > best[0]:
    startv, endp, endv = best
    startp = endp - (endv - startv)
    print("字索引范围", startp, "..", endp, " 文件偏移", 4+startp*4, "..", 4+endp*4)
    for o in range(max(0, startp-8), min(len(W), endp+16), 8):
        print(f"  [{o:6d}] {4+o*4:#08x} " + " ".join(f"{x:>6d}" for x in W[o:o+8]))
