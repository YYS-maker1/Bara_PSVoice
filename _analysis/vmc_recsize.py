import sys, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
import struct
words = struct.unpack("<I", B[:4])[0]
code = B[4:4 + words * 4]
print("代码区字节数", len(code))
res = []
for R in range(2, 65):
    n = len(code) // R
    if n < 500:
        continue
    firsts = [code[k*R] for k in range(n)]
    c = collections.Counter(firsts)
    # 集中度：前三名占比 + 不同值个数
    top = sum(v for _, v in c.most_common(3)) / n
    res.append((top, len(c), R, n, c.most_common(4)))
res.sort(reverse=True)
print("=== 记录长度候选（按首字节集中度排序）===")
for top, nd, R, n, ex in res[:8]:
    print(f"  R={R:>2} 条数={n:>6} 首字节不同值={nd:>3} 前3占比={top*100:5.1f}%  例={ex}")
