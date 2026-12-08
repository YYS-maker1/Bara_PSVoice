import sys, struct, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
def parse_afs(path):
    f=open(path,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
    t=f.read(n*8); ent=[struct.unpack("<II", t[i*8:i*8+8]) for i in range(n)]
    return f,n,ent

for p,label in [(r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS","PS2 afs02")]:
    f,n,ent=parse_afs(p)
    print("="*70); print(label, n, "entries")
    for i in (0,1,2,3,4,7602,15203):
        off,size=ent[i]; f.seek(off); d=f.read(48)
        print(f"[{i}] size={size}")
        print("   hex:", d.hex(" "))
    f.close()
