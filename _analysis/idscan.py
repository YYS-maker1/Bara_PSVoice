import sys, struct, zlib, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]

ID = re.compile(rb'[a-z][a-z0-9][0-9]{6}')
hits=collections.Counter()
examples=[]
for i in range(n):
    off,size=ent[i]; f.seek(off); d=f.read(min(size,400000))
    # 去 ZPRS 压缩：粗暴地找所有 ZPRS 块解压
    blobs=[d]
    j=0
    while True:
        j=d.find(b"ZPRS", j)
        if j<0: break
        raw=struct.unpack("<I", d[j+4:j+8])[0]
        try:
            dec=zlib.decompressobj().decompress(d[j+8:j+8+raw+65536])
            if len(dec)>=raw: blobs.append(dec)
        except Exception: pass
        j+=4
    for b in blobs:
        for m in ID.finditer(b):
            hits[m.group().decode()] += 1
            if len(examples)<12:
                s=max(0,m.start()-60); e=min(len(b), m.end()+60)
                ctx=b[s:e].decode("cp932","replace").replace("\x00","·")
                examples.append((i, m.group().decode(), ctx))
print("AFS01 中形如语音ID的字符串出现次数(去重):", len(hits))
print("总出现:", sum(hits.values()))
print("最常见前 15:", hits.most_common(15))
print()
for i,vid,ctx in examples[:10]:
    print(f"[entry {i}] {vid}")
    print("   ", ctx[:160])
f.close()
