import sys, struct, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
f=open(P,"rb"); f.seek(0,2); total=f.tell()
f.seek(0); f.read(4); n=struct.unpack("<I",f.read(4))[0]
t=f.read(n*8); ent=[struct.unpack("<II",t[i*8:i*8+8]) for i in range(n)]
last_end=max(o+s for o,s in ent)
f.seek(last_end); tail=f.read(total-last_end); f.close()

first=tail.find(b"a1030001")
print("名字表起点(相对尾部):", first, " 绝对:", last_end+first)
print("表区长度:", len(tail)-first)
print("若 15204 条:", (len(tail)-first)/15204, "字节/条")
# 观察前几条的间隔
pos=[m.start() for m in re.finditer(rb'a10300\d\d', tail[:400])]
print("前几条位置:", pos[:6], " 间隔:", [pos[i+1]-pos[i] for i in range(min(5,len(pos)-1))])
print("第一条原始 48 字节:", tail[first:first+48].hex(" "))
