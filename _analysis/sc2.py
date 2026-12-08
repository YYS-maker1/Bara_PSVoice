import sys, struct, zlib, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]

def sections(off,size):
    f.seek(off); d=f.read(size)
    pos=0; out=[]
    while pos+20 <= len(d):
        a,b = struct.unpack("<II", d[pos:pos+8])
        name = d[pos+8:pos+17]
        typ = d[pos+17] if pos+17 < len(d) else 0
        out.append((pos,a,b,name,typ))
        # 名字后面 3 字节填充，然后可能直接是 ZPRS
        nxt = pos+20
        out[-1] = (pos,a,b,name,typ)
        # 判断这一段长度：用 next 段的偏移无法预知，先粗略用 a
        step = a if 0 < a < len(d) and pos+a < len(d) else 0
        if step == 0: break
        pos += step
    return d,out

d,secs = sections(ent[0][0], ent[0][1])
print("entry0 前 3 段:")
for s in secs[:3]:
    print(f"  pos={s[0]} a={s[1]} b={s[2]} name={s[3]!r} type={s[4]:#x}")

# 直接找 ZPRS 并解压
i = d.find(b"ZPRS")
while i != -1 and i < 0x2000:
    rsz = struct.unpack("<I", d[i+4:i+8])[0]
    try:
        dec = zlib.decompress(d[i+8:i+8+rsz+4096])
    except Exception as e:
        print("  zlib 失败:", e); dec=None
    if dec:
        print(f"\nZPRS @ {i:#x} raw={rsz} 解压={len(dec)}")
        print("  头部 hex:", dec[:48].hex(" "))
        txt = dec.decode("cp932","replace")
        print("  文本样例:", txt[:400].replace("\x00","·"))
        # 数一下像日文的行
        import re
        jp = sum(1 for ch in dec.decode("cp932","ignore") if '\u3040'<=ch<='\u30ff' or '\u4e00'<=ch<='\u9fff')
        print("  日文字符数:", jp)
        break
    i = d.find(b"ZPRS", i+1)
f.close()
