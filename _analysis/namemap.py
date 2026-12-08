import sys, struct, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
f=open(P,"rb"); f.seek(0,2); total=f.tell()
f.seek(0); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
last_end=max(o+s for o,s in ent)
f.seek(last_end); tail=f.read(total-last_end); f.close()

pat=re.compile(rb'([a-z0-9]{8})\.adx')
ms=[(m.start(), m.group(1).decode()) for m in pat.finditer(tail)]
print("名字条数:", len(ms))
deltas=collections.Counter(ms[i+1][0]-ms[i][0] for i in range(len(ms)-1))
print("间隔分布(前5):", deltas.most_common(5))
rec=deltas.most_common(1)[0][0]
print("推断记录大小:", rec, " 首条偏移:", ms[0][0])
# 建立 index -> name，假设第 0 条对应 ent[0]
idx={}
for k,(pos,name) in enumerate(ms):
    idx[k]=name
print("映射条数:", len(idx), "  AFS 条目:", n)
for probe in ("mn070040","mt070020","ka030408"):
    hits=[k for k,v in idx.items() if v==probe]
    print(f"  {probe}: index={hits[:3]}", end="")
    if hits:
        o,s=ent[hits[0]]
        f2=open(P,"rb"); f2.seek(o); hd=f2.read(16); f2.close()
        ch=hd[7]; rate=struct.unpack(">I",hd[8:12])[0]; ns=struct.unpack(">I",hd[12:16])[0]
        print(f"  offset={o} size={s} ch={ch} rate={rate} 时长={ns/rate:.2f}s")
    else:
        print()
