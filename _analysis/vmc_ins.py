import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
words = struct.unpack("<I", B[:4])[0]
n = words // 3
print("头部字数 =", words, " 指令数 =", n, " 代码结束 =", 4 + words*4, " 池起点实测 686728")
body = B[4:4+words*4]
INS = [struct.unpack("<3I", body[i*12:(i+1)*12]) for i in range(n)]
ops = collections.Counter(op for op, a, b in INS)
print("op 分布:", ops.most_common(40))
print()
for op in sorted(ops):
    ar = [a for o, a, b in INS if o == op]
    br = [b for o, a, b in INS if o == op]
    print(f"op {op:3d} n={len(ar):6d} a:[{min(ar)},{max(ar)}] distinct={len(set(ar)):>5} | b:[{min(br)},{max(br)}] distinct={len(set(br)):>5}")
