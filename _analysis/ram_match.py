import sys, os, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAM = r"D:\Cyc Rose\Bara_re\_analysis\ee_ram.bin"
VMC = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
data = open(RAM, "rb").read()
print("RAM", len(data))
for fn in sorted(os.listdir(VMC)):
    B = open(os.path.join(VMC, fn), "rb").read()
    if len(B) < 300:
        continue
    # 用代码区前 40 字节 + 文件头做签名
    sig = B[:48]
    i = data.find(sig)
    # 再用文本池前 60 字节
    j = data.find(B[686728:686728+60]) if len(B) > 686800 else -1
    print(f"  {fn:<16} size={len(B):>8}  头部命中={i if i>=0 else '-'}  池命中={j if j>=0 else '-'}")
