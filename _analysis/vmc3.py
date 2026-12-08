import sys, struct, zlib, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
ID = re.compile(rb'[a-z][a-z0-9][0-9]{6}')
seq=[]; blobs=[]
for i in range(n):
    off,size=ent[i]; f.seek(off); d=f.read(min(size,2000000))
    j=0
    while True:
        j=d.find(b"ZPRS", j)
        if j<0: break
        raw=struct.unpack("<I", d[j+4:j+8])[0]
        try:
            dec=zlib.decompressobj().decompress(d[j+8:j+8+raw+65536])
        except Exception:
            dec=None
        if dec and len(dec)>=raw:
            ids=[m.group().decode() for m in ID.finditer(dec)]
            if len(ids)>50:
                blobs.append((i,len(ids),dec))
                seq.extend(ids)
        j+=4
f.close()
print("含大量ID的脚本blob数:", len(blobs), " 总ID数:", len(seq), " 去重:", len(set(seq)))
print("AFS02 条目数: 15204")
print("前5:", seq[:5])
print()
# 结构观察：取第一个大 blob，找文本+ID 边界
big=max(blobs, key=lambda x:x[1])[2]
m=re.search(rb'[\x82-\x83][\x9f-\xf1].{0,80}?\x00{2,}', big)
# 找一个 ID 簇起点
mm=ID.search(big)
if mm:
    s=max(0,mm.start()-96); print("ID 簇附近原始字节:")
    for k in range(s, min(len(big), mm.start()+64), 16):
        print(f"  {k:06X}  {big[k:k+16].hex(' ')}  {''.join(chr(c) if 32<=c<127 else '.' for c in big[k:k+16])}")
