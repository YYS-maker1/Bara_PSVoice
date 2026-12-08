import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAM=open(r"D:\Cyc Rose\Bara_re\_analysis\ee_ram.bin","rb").read()
VMC=open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\op.vmc.bin","rb").read()
BASE=14755200; LO=BASE; HI=BASE+len(VMC); N=len(VMC)
c=collections.Counter()
for i in range(0,len(RAM)-4,4):
    v=struct.unpack_from("<I",RAM,i)[0]
    if LO<=v<HI:
        off=v-LO
        if off>0 and VMC[off-1]==0:      # 必须是字符串起点
            c[v]+=1
print("指向字符串起点的候选指针:", len(c), " 总出现:", sum(c.values()))
def s(off):
    e=off
    while e<N and VMC[e] and e-off<40: e+=1
    try: return VMC[off:e].decode("cp932").replace("\r\n","⏎")[:30]
    except Exception: return ""
top=c.most_common(15)
for v,n in top:
    print(f"  {v:#010x} x{n:<3} op.vmc+{v-LO:#07x}  {s(v-LO)!r}")
print("出现 >=2 次的:", sum(1 for v,n in c.items() if n>=2))
