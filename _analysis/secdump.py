import sys, struct, zlib, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]

def sections(idx):
    off,size=ent[idx]; f.seek(off); d=f.read(size)
    pos=0; out=[]
    while pos+20 <= len(d):
        a,b = struct.unpack("<II", d[pos:pos+8])
        nm = d[pos+8:pos+17]
        typ = d[pos+17]
        payload = d[pos+20:pos+20+a-20]
        kind = payload[:4]
        if kind == b"ZPRS":
            raw=struct.unpack("<I", payload[4:8])[0]
            try:
                dec=zlib.decompressobj().decompress(payload[8:])
                inner = dec[:4]
                sz = len(dec)
            except Exception:
                inner=b"??"; sz=0
            kind = b"ZPRS:"+inner
        else:
            dec=payload; sz=len(payload)
        out.append((pos,a,b,nm,typ,kind,sz,dec[:600]))
        if a < 20 or pos+a > len(d): break
        pos += a
    return out

for idx in (0, 361, 939):
    print("="*70); print(f"entry {idx} size={ent[idx][1]}")
    for pos,a,b,nm,typ,kind,sz,sample in sections(idx)[:8]:
        print(f"  pos={pos:>8} a={a:>8} b={b:>8} type={typ:#04x} kind={kind!r} size={sz}")
        try: s=nm.decode("cp932")
        except: s=repr(nm)
        print(f"      name={s!r}")
        if b"TIM2" not in kind and sz>0 and sz<200000:
            txt=sample.decode("cp932","replace").replace("\x00","·")
            print(f"      sample={txt[:120]}")
f.close()
