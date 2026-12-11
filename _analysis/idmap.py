"""idmap.py：建立 语音ID -> (AFS索引, 时长) 映射，缓存为 id_dur.tsv"""
import sys, struct, re, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\id_dur.tsv"

if os.path.exists(OUT) and "--force" not in sys.argv:
    print("缓存已存在:", OUT)
    sys.exit(0)

f = open(P, "rb"); f.seek(0, 2); total = f.tell()
f.seek(0); f.read(4); n = struct.unpack("<I", f.read(4))[0]
t = f.read(n * 8)
ent = [struct.unpack("<II", t[i*8:i*8+8]) for i in range(n)]
last_end = max(o + s for o, s in ent)
f.seek(last_end); tail = f.read(total - last_end); f.close()
print(f"AFS02: {n} 条目, 尾部 {len(tail)} 字节")

pat = re.compile(rb'([a-z0-9]{8})\.adx')
ms = [(m.start(), m.group(1).decode()) for m in pat.finditer(tail)]
print("名字条数:", len(ms))

# 用 ps2_voices.tsv 的 seconds 列（按 AFS 索引）
sec = {}
for line in open(r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 5 and p[0].isdigit():
        sec[int(p[0])] = float(p[4])

rows = []
for k, (pos, name) in enumerate(ms):
    rows.append((name, k, sec.get(k, "")))
with open(OUT, "w", encoding="utf-8") as fo:
    fo.write("id\tindex\tseconds\n")
    for r in rows:
        fo.write(f"{r[0]}\t{r[1]}\t{r[2]}\n")
print(f"写出 {OUT}: {len(rows)} 条")
for probe in ("mn070040", "mt070020", "ka030408", "kn070202"):
    hit = [r for r in rows if r[0] == probe]
    print(f"  {probe}: {hit[:2]}")
