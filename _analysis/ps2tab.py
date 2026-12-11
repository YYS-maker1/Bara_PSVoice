import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
off,size=ent[939]; f.seek(off); d=f.read(size)
f.close()
txt=d.decode("cp932","replace")
lines=[l.rstrip() for l in txt.split("\n")]
print("行数:", len(lines))
# 找分组标题和 光伸 相关
for i,l in enumerate(lines):
    if "光伸" in l or (l.startswith("[") and l.endswith("]")):
        print(f"  [{i}] {l[:120]}")
