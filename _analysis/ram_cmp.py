import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAM=open(r"D:\Cyc Rose\Bara_re\_analysis\ee_ram.bin","rb").read()
V=open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\op.vmc.bin","rb").read()
BASE=14755200
seg=RAM[BASE:BASE+len(V)]
print("文件长度",len(V),"内存段长度",len(seg))
n=min(len(V),len(seg))
diffs=[i for i in range(n) if V[i]!=seg[i]]
print("逐字节差异:",len(diffs), f"({100.0*len(diffs)/n:.2f}%)")
# 差异按 4 字节分组统计
words=set(i//4 for i in diffs)
print("涉及的字(4字节)数:",len(words))
cnt=0
for i in diffs[:12]:
    w=i//4*4
    print(f"  off={i:#08x}  file={V[w:w+4].hex(' ')}  ram={seg[w:w+4].hex(' ')}  u32 file={struct.unpack('<I',V[w:w+4])[0]:#x} ram={struct.unpack('<I',seg[w:w+4])[0]:#x}")
# 差异分布：按 1/16 段统计
import collections
c=collections.Counter()
for i in diffs: c[i*16//n]+=1
print("差异分布(按文件 1/16 分段):", dict(sorted(c.items())))
