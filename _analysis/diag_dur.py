"""诊断：按 AFS 条目索引分箱看 字/秒 是否随索引漂移（名字表错位的判据）"""
import sys, re, statistics
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

idx_of, dur = {}, {}
for line in open(r"D:\Cyc Rose\Bara_re\_analysis\id_dur.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) == 3 and p[2] and p[2] != "seconds":
        idx_of[p[0]] = int(p[1]); dur[p[0]] = float(p[2])

def body(s):
    t = s.replace("\\n", "").replace("\u3000", " ").strip()
    if "「" in t: t = t.split("「", 1)[1]
    return re.sub(r"\s+", "", t.replace("」", ""))

rows = []
for line in open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pairs.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 7 or p[0] == "file": continue
    vid, text = p[4], p[6]
    if not vid or not text or vid not in dur: continue
    b = body(text)
    if dur[vid] < 0.2 or not b: continue
    rows.append((idx_of[vid], len(b)/dur[vid]))

rows.sort()
print(f"样本 {len(rows)}")
print("AFS 索引分箱（每 1000）:")
print(f"  {'bin':<14}{'n':>5}{'中位字/s':>10}{'2..10内':>9}")
B = 1000
lo = 0
while lo < 16000:
    seg = [r for i, r in rows if lo <= i < lo + B]
    if seg:
        med = statistics.median(seg)
        within = sum(1 for r in seg if 2 <= r <= 10) / len(seg)
        print(f"  {lo:>5}..{lo+B:<7}{len(seg):>5}{med:>10.2f}{within:>9.0%}")
    lo += B

# 名字表记录密度检查：相邻名字间隔
import struct
P = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
f = open(P, "rb"); f.seek(0, 2); total = f.tell()
f.seek(0); f.read(4); n = struct.unpack("<I", f.read(4))[0]
t = f.read(n*8)
ent = [struct.unpack("<II", t[i*8:i*8+8]) for i in range(n)]
last_end = max(o+s for o, s in ent)
f.seek(last_end); tail = f.read(total-last_end); f.close()
pat = re.compile(rb'([a-z0-9]{8})\.adx')
ms = [(m.start(), m.group(1).decode()) for m in pat.finditer(tail)]
print(f"\n名字表: 名字 {len(ms)} / 条目 {n} / 尾部 {len(tail)} 字节 / 名字表起点 {ms[0][0]}")
gaps = [ms[i+1][0]-ms[i][0] for i in range(len(ms)-1)]
from collections import Counter
print("  间隔分布:", Counter(gaps).most_common(6))
# 48 字节记录下的位置是否单调对齐
first = ms[0][0]
mis = [(i, pos-first) for i, (pos, nm) in enumerate(ms) if (pos-first) % 48 != 0]
print(f"  与 48 字节网格不吻合的名字数: {len(mis)}  {mis[:5]}")
# 名称顺序是否与编号顺序一致
dis = 0
for i in range(len(ms)-1):
    try:
        a, b = ms[i][1], ms[i+1][1]
        if a[:2] == b[:2] and int(a[2:4]) == int(b[2:4]):
            if int(a[4:]) > int(b[4:]): dis += 1
    except Exception:
        pass
print(f"  同前缀同章节的相邻名字里，编号逆序的有 {dis} 处")
