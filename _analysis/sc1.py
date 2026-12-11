import sys, struct, zlib, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
print("afs01 entries:", n)
kinds=collections.Counter()
samples={}
for i in range(n):
    off,size=ent[i]; f.seek(off); d=f.read(min(size,32))
    k = d[:4]
    kinds[k]+=1
    if k in (b"ZPRS",) and "zprs" not in samples: samples["zprs"]=(i,off,size)
    if k not in (b"ZPRS",) and "raw" not in samples: samples["raw"]=(i,off,size)
print("头 4 字节分布(前20):", kinds.most_common(20))
print("样例:", samples)

for tag,(i,off,size) in samples.items():
    f.seek(off); d=f.read(size)
    print("="*70); print(f"{tag}: entry {i} off={off} size={size}")
    if d[:4]==b"ZPRS":
        raw_size=struct.unpack("<I", d[4:8])[0]
        try:
            dec=zlib.decompress(d[8:])
            print(f"  ZPRS raw_size={raw_size} 解压后={len(dec)}")
            print("  解压头 64:", dec[:64])
            print("  文本预览:", dec[:300].decode("cp932","replace"))
        except Exception as e:
            print("  解压失败", e)
    else:
        print("  头 96 字节:", d[:96].hex(" "))
        print("  文本预览:", d[:300].decode("cp932","replace"))
f.close()
