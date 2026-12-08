import sys, struct, zlib, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS01.AFS"
f=open(P,"rb"); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
off,size=ent[2576]; f.seek(off); d=f.read(size); f.close()

ID = re.compile(rb'[a-z][a-z0-9][0-9]{6}')
secs=[]; pos=0
while pos+20 <= len(d):
    a,b=struct.unpack("<II", d[pos:pos+8]); nm=d[pos+8:pos+17]
    if a<20 or pos+a>len(d): break
    payload=d[pos+20:pos+a]; body=None
    if payload[:4]==b"ZPRS":
        try:
            dec=zlib.decompressobj().decompress(payload[8:])
            body=dec
        except Exception: pass
    else: body=payload
    if body is not None and nm.strip(b"\x00").endswith(b".vmc"):
        secs.append((nm.split(b"\x00")[0].decode("latin1"), body))
    pos+=a

print("找到 .vmc 段:", len(secs), [s[0] for s in secs][:12])
total=0; seq=[]
for nm,body in secs:
    ids=[m.group().decode() for m in ID.finditer(body)]
    total+=len(ids); seq.extend(ids)
print("所有 .vmc 里的 ID 出现总数:", total, " 去重:", len(set(seq)))
print("AFS02 条目数: 15204")
print()
# 检查两个 ID 在 PC 表里是否被使用
pc=open(r"D:\Cyc Rose\Bara_re\spt\voiceflag.tbl","rb").read()
cnt=struct.unpack("<I", pc[16:20])[0]
pids=set()
for i in range(cnt):
    o=32+i*16
    pids.add(pc[o:o+8].decode("latin1"))
for v in ("mt070020","ka070024","ka070023"):
    print(f"  {v}: PC voiceflag.tbl 里 {'有(PC会播)' if v in pids else '没有(PC不播 → 缺口!)'}")
print()
print("PS2 顺序序列前 5:", seq[:5], " 末尾:", seq[-3:])
