import os, re, struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT=r"D:\Cyc Rose\Bara_re"
def scan(path, label):
    with open(path,"rb") as f:
        f.read(4); n=struct.unpack("<I",f.read(4))[0]; tab=f.read(n*8)
        hits=[]
        for i in range(n):
            off,size=struct.unpack_from("<II",tab,i*8)
            if size < 200 or size > 400000: continue
            f.seek(off); d=f.read(size)
            if b"@sc" not in d: continue
            try: t=d.decode("cp932")
            except Exception: continue
            if t.count("@sc")>=5 and "[" in t:
                hits.append((i,size,t))
    print("%s: %d 条, 命中 %d" % (label, n, len(hits)))
    for i,size,t in hits[:4]:
        print("   entry %d (%d bytes) 首行: %s" % (i, size, t.splitlines()[0][:60] if t.splitlines() else ""))
    return hits
h1=scan(os.path.join(ROOT,"..","..","E_dummy"), "skip") if False else None
h=scan(r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS","PS2 AFS01")
if h:
    open(os.path.join(ROOT,"_analysis","scenevoice_ps2.txt"),"w",encoding="utf-8",newline="\n").write(h[0][2])
    print("写出 _analysis/scenevoice_ps2.txt")
h2=scan(os.path.join(ROOT,"_analysis","psp","afs01.afs"),"PSP afs01")
if h2:
    open(os.path.join(ROOT,"_analysis","scenevoice_psp.txt"),"w",encoding="utf-8",newline="\n").write(h2[0][2])
    print("写出 _analysis/scenevoice_psp.txt")
