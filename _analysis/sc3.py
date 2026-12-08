import sys, struct, zlib, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]

def blobs(off,size):
    """在 AFS 条目里找 ZPRS 块（可能多个），返回解压后的数据列表"""
    f.seek(off); d=f.read(size)
    out=[]; i=0
    while True:
        i=d.find(b"ZPRS", i)
        if i<0: break
        raw=struct.unpack("<I", d[i+4:i+8])[0]
        try:
            dec=zlib.decompressobj().decompress(d[i+8:i+8+raw+65536])
            if len(dec)>=raw: out.append(dec)
        except Exception: pass
        i+=4
    return out

types=collections.Counter(); ex=[]
for i in range(min(n,400)):
    off,size=ent[i]
    for b in blobs(off,size):
        head=b[:4]
        is_tim2 = head==b"TIM2"
        types[(head if is_tim2 else b"other")]+=1
        if not is_tim2 and len(b)>2000:
            jp=sum(1 for ch in b.decode("cp932","ignore") if '\u3040'<=ch<='\u30ff' or '\u4e00'<=ch<='\u9fff')
            if jp>200 and len(ex)<3:
                ex.append((i,len(b),jp,b))
print("前 400 条里的 ZPRS 内容类型:", types.most_common(5))
for i,ln,jp,b in ex:
    print("="*70)
    print(f"entry {i} len={ln} 日文字符={jp}")
    print("头 64 hex:", b[:64].hex(" "))
    txt=b.decode("cp932","replace")
    print("文本片段:", txt[:500].replace("\x00","·"))
f.close()
