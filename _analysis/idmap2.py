"""重建 id -> (AFS条目, 时长) 映射（网格记录号 + 11 = 条目下标），并用 PC 时长交叉验证"""
import sys, struct, statistics
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
OUT = r"D:\Cyc Rose\Bara_re\_analysis\id_dur.tsv"

pc = {}
for line in open(r"D:\Cyc Rose\Bara_re\_analysis\pc_dur.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) == 4 and p[0] != "id":
        pc[p[0]] = float(p[2])
sec = {}
for line in open(r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 5 and p[0].isdigit():
        sec[int(p[0])] = float(p[4])

f = open(P, "rb"); f.seek(0, 2); total = f.tell()
f.seek(0); f.read(4); n = struct.unpack("<I", f.read(4))[0]
t = f.read(n*8)
ent = [struct.unpack("<II", t[i*8:i*8+8]) for i in range(n)]
last_end = max(o+s for o, s in ent)
f.seek(last_end); tail = f.read(total-last_end); f.close()
start, SHIFT = 1068, 11

rows = []
for r in range((len(tail)-start)//48):
    rec = tail[start+48*r:start+48*r+48]
    nm = rec[0:44].split(b"\x00")[0].decode("latin1")
    if not nm.endswith(".adx"):
        continue
    nm = nm[:-4]
    e = r + SHIFT
    if 0 <= e < n and e in sec:
        rows.append((nm, e, sec[e]))

with open(OUT, "w", encoding="utf-8") as fo:
    fo.write("id\tindex\tseconds\n")
    for r in rows:
        fo.write(f"{r[0]}\t{r[1]}\t{r[2]}\n")
print(f"写出 {OUT}: {len(rows)} 条")

errs = []
for nm, e, s in rows:
    if nm in pc and pc[nm] > 0.2 and s > 0.2:
        errs.append(abs(s - pc[nm]) / pc[nm])
print(f"与 PC 同时长比对 n={len(errs)} 中位误差={statistics.median(errs):.5f} "
      f"<1% 比例={sum(1 for x in errs if x<0.01)/len(errs):.1%}")
for probe in ("mn070040", "kn070202", "kn070203", "mt070020"):
    hit = [r for r in rows if r[0] == probe]
    print(f"  {probe}: {hit}")
