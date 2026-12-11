import sys, os, struct, zlib, re, csv
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT=r"D:\Cyc Rose\Bara_re"
ID=re.compile(rb'[a-z][a-z0-9][0-9]{6}')

# 1) PS2 脚本里的 ID 顺序
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
seq=[]
for i in range(n):
    off,size=ent[i]; f.seek(off); d=f.read(min(size,2000000))
    j=0
    while True:
        j=d.find(b"ZPRS", j)
        if j<0: break
        raw=struct.unpack("<I", d[j+4:j+8])[0]
        try: dec=zlib.decompressobj().decompress(d[j+8:j+8+raw+65536])
        except Exception: dec=None
        if dec and len(dec)>=raw:
            ids=[m.group().decode() for m in ID.finditer(dec)]
            if len(ids)>50: seq.extend(ids)
        j+=4
f.close()

# 2) PS2 音频时长（第 k 条 = AFS02 的 k 号）
ps2={}
for r in csv.DictReader(open("ps2_voices.tsv",encoding="utf-8"),delimiter="\t"):
    ps2[int(r["index"])]=float(r["seconds"])

# 3) PC 侧每个 ID 的时长
pc={}
for ch in ("az","ho","ka","ma","mi","mt","nr","sh"):
    vt=os.path.join(ROOT,"cdvaw",ch+".vtb"); vp=os.path.join(ROOT,"cdvaw",ch+".vpk")
    if not os.path.exists(vt): continue
    tb=open(vt,"rb").read(); big=open(vp,"rb").read()
    for i in range(0,len(tb)-11,12):
        vid=tb[i:i+8].decode("latin1"); off=struct.unpack("<I",tb[i+8:i+12])[0]
        h=big[0x40+off:0x40+off+0x60]
        di=h.find(b"data")
        if di<0 or len(h)<di+8: continue
        dsz=struct.unpack("<I",h[di+4:di+8])[0]
        rate=struct.unpack("<I",h[di-12:di-8])[0] if di>=12 else 22050
        if rate<8000 or rate>48000: rate=22050
        pc[vid]=dsz/(rate*2)

hit=same=0; diffs=[]
for k,vid in enumerate(seq[:2000]):
    if vid in pc and k in ps2:
        hit+=1
        d=abs(pc[vid]-ps2[k])
        if d < 0.35: same+=1
        elif len(diffs)<8: diffs.append((k,vid,round(pc[vid],2),round(ps2[k],2)))
print(f"前2000个ID中可比对: {hit}, 时长吻合(<0.35s): {same} ({same/max(hit,1)*100:.1f}%)")
print("不吻合样例:", diffs[:6])
