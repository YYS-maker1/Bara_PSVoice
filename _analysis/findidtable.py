import sys, struct, zlib, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]

VOICE = re.compile(rb'(?:mt|ka|mn|kn|mi|nr|nz|az|ma|ho|sh|m1|a1|h1|26|39|n[0-9])[0-9]{6}')
best=[]
for i in range(n):
    off,size=ent[i]; f.seek(off); d=f.read(min(size,600000))
    pos=0
    while pos+20 <= len(d):
        a,b = struct.unpack("<II", d[pos:pos+8])
        if a < 20 or pos+a > len(d): break
        payload=d[pos+20:pos+a]
        body=None
        if payload[:4]==b"ZPRS":
            raw=struct.unpack("<I", payload[4:8])[0]
            try:
                dec=zlib.decompressobj().decompress(payload[8:])
                if len(dec)>=raw: body=dec
            except Exception: pass
        if body is None and payload[:4] not in (b"TIM2",):
            body=payload
        if body:
            hits=VOICE.findall(body)
            if len(hits)>=20:
                best.append((len(hits), i, pos, d[pos+8:pos+17].decode("cp932","replace"), body[:300]))
        pos+=a
best.sort(reverse=True)
print("含大量语音ID的段:", len(best))
seen=set()
for cnt,i,pos,nm,head in best[:10]:
    print("="*70)
    print(f"entry={i} pos={pos} name={nm!r} ID命中={cnt}")
    print("  头:", head.decode("cp932","replace").replace("\x00","·")[:240])
f.close()
