import sys, struct, zlib
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
off,size=ent[7602]; f.seek(off); d=f.read(128)
print("ADX-ish entry, size=",size)
for i in range(0,128,16):
    print(f"  {i:03X}  {d[i:i+16].hex(' ')}  {''.join(chr(c) if 32<=c<127 else '.' for c in d[i:i+16])}")

# 再看一个大条目和文件末尾
for idx in (0,):
    off,size=ent[idx]; f.seek(off); d=f.read(96)
    print(f"\nbig entry [{idx}] size={size}")
    for i in range(0,96,16):
        print(f"  {i:03X}  {d[i:i+16].hex(' ')}  {''.join(chr(c) if 32<=c<127 else '.' for c in d[i:i+16])}")
