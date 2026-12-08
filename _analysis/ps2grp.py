import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
off,size=ent[939]; f.seek(off); f.seek(off); d=f.read(size); f.close()
lines=[l.rstrip() for l in d.decode("cp932","replace").split("\n")]
print("=== PS2 表 [要＆光伸] 段 (行 130..161) ===")
for i in range(130,162):
    if i < len(lines): print(f"  {i:>3} {lines[i][:110]}")
