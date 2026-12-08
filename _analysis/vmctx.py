import sys, struct, zlib, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
off,size=ent[2576]; f.seek(off); d=f.read(size); f.close()
pos=0; body=None
while pos+20 <= len(d):
    a,b=struct.unpack("<II", d[pos:pos+8]); nm=d[pos+8:pos+17]
    if a<20 or pos+a>len(d): break
    if nm.startswith(b"0102.vmc"):
        payload=d[pos+20:pos+a]
        body=payload
        if payload[:4]==b"ZPRS":
            body=zlib.decompressobj().decompress(payload[8:])
        break
    pos+=a
ID = re.compile(rb'[a-z]{2}[0-9]{6}')
hits=[m for m in ID.finditer(body)][:400]
print("ID 命中(前400):", len(hits))
shown=0
for m in hits:
    s=max(0,m.start()-80); e=min(len(body), m.end()+160)
    ctx=body[s:e]
    # 只有当附近有日文才展示
    dec=ctx.decode("cp932","replace")
    if any('\u3040'<=c<='\u30ff' or '\u4e00'<=c<='\u9fff' for c in dec):
        print("="*70)
        print("ID:", m.group().decode(), " @", hex(m.start()))
        print("  ", dec.replace("\x00","·").replace("\r","").replace("\n","⏎")[:240])
        shown+=1
        if shown>=6: break
