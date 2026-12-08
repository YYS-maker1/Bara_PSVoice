import sys, struct, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
f=open(P,"rb"); f.seek(0,2); total=f.tell()
f.seek(0); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
last_end=max(o+s for o,s in ent)
print(f"文件大小={total}  最后条目结束={last_end}  尾部剩余={total-last_end}")
f.seek(last_end)
tail=f.read(total-last_end)
f.close()
print("尾部头 64 字节:", tail[:64].hex(" "))
print("尾部 ascii:", tail[:200])
ID=re.compile(rb'[a-z][a-z0-9][0-9]{6}')
hits=[m.group() for m in ID.finditer(tail)]
print("尾部 ID 数:", len(hits), "去重:", len(set(hits)))
print("前 10:", [h.decode() for h in hits[:10]])
