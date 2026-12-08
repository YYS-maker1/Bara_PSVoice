import sys, struct, zlib, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
off,size=ent[2576]; f.seek(off); d=f.read(size); f.close()
# 定位 0102.vmc 段
pos=0
while pos+20 <= len(d):
    a,b=struct.unpack("<II", d[pos:pos+8]); nm=d[pos+8:pos+17]
    if a<20 or pos+a>len(d): break
    if nm.startswith(b"0102.vmc"):
        payload=d[pos+20:pos+a]
        body=payload
        if payload[:4]==b"ZPRS":
            raw=struct.unpack("<I",payload[4:8])[0]
            body=zlib.decompressobj().decompress(payload[8:])
            print("ZPRS raw=",raw,"解压=",len(body))
        print("段长:", len(body), " 头 48:", body[:48].hex(" "))
        # 试 16 字节记录
        for rec in (16,12,8):
            if len(body)%rec==0:
                print(f"  长度可被 {rec} 整除 -> {(len(body)//rec)} 条")
        rec=16
        for i in range(4):
            o=i*rec
            print(f"   rec{i}: {body[o:o+rec].hex(' ')}  id={body[o:o+8]!r}")
        break
    pos+=a
