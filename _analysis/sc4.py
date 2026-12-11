import sys, struct, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]

def jp_runs(b, minlen=6):
    """找出 cp932 日文连续段"""
    runs=[]; i=0; L=len(b)
    cur=[]
    while i < L:
        c=b[i]
        if 0x81<=c<=0x9F or 0xE0<=c<=0xFC:
            if i+1<L:
                try:
                    ch=bytes(b[i:i+2]).decode("cp932")
                    if '\u3040'<=ch<='\u30ff' or '\u4e00'<=ch<='\u9fff' or ch in '、。「」…':
                        cur.append(ch); i+=2; continue
                except Exception: pass
        if 32<=c<127 and cur:
            cur.append(chr(c)); i+=1; continue
        if len(cur)>=minlen: runs.append("".join(cur))
        cur=[]; i+=1
    if len(cur)>=minlen: runs.append("".join(cur))
    return runs

best=[]
for i in range(n):
    off,size=ent[i]; f.seek(off); d=f.read(min(size,300000))
    runs=jp_runs(d)
    tot=sum(len(r) for r in runs)
    if tot>100:
        best.append((tot,i,size,runs[:4]))
best.sort(reverse=True)
print("含日文文本的条目数:", len(best), "/", n)
for tot,i,size,sample in best[:6]:
    print("="*70)
    print(f"entry {i} size={size} 日文总长={tot}")
    for s in sample: print("   ", s[:90])
f.close()
