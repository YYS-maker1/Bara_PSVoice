import sys, struct, zlib, re, collections, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"D:\Cyc Rose\Bara_re\_analysis\psp\afs01.afs"
if not os.path.exists(P):
    print("缺文件", P); sys.exit()
B = open(P, "rb").read()
print("PSP afs01 大小", len(B), "magic", B[:4])
n = struct.unpack("<I", B[4:8])[0]
print("条目数", n)
ent = [struct.unpack("<II", B[8+i*8:16+i*8]) for i in range(min(n, 4000))]
# 扫前 40 个条目里的段名
names = collections.Counter()
for k in range(min(n, 60)):
    o, s = ent[k]
    d = B[o:o+min(s, 400000)]
    for m in re.finditer(rb'([0-9a-z_]{2,10}\.(?:vmc|lst|spt|txt|dat))', d[:200000]):
        names[m.group(1).decode("ascii", "replace")] += 1
print("段名(前 20):", names.most_common(20))
# 找可读日文文本密度最高的条目
IDRE = re.compile(rb'[a-z][a-z0-9][0-9]{6}')
best = []
for k in range(min(n, 400)):
    o, s = ent[k]
    d = B[o:o+min(s, 300000)]
    jp = sum(1 for i in range(0, len(d)-1, 2) if 0x81 <= d[i] <= 0x84 and 0x40 <= d[i+1] <= 0xfc)
    if len(d) > 1000:
        best.append((jp / (len(d)/2), k, len(d)))
best.sort(reverse=True)
print("日文密度最高的条目:", best[:8])
