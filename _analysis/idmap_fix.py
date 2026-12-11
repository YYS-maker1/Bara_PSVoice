"""用 PC 时长（同一批录音）反解 PS2 名字表 -> AFS 条目 的下标映射
候选: entry = 48字节网格记录号 r + shift
"""
import sys, struct, statistics
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"

# PC 时长
pc = {}
for line in open(r"D:\Cyc Rose\Bara_re\_analysis\pc_dur.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) == 4 and p[0] != "id":
        pc[p[0]] = float(p[2])

# AFS 条目时长（ps2_voices.tsv）
sec = {}
for line in open(r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 5 and p[0].isdigit():
        sec[int(p[0])] = float(p[4])

# 名字表网格
f = open(P, "rb"); f.seek(0, 2); total = f.tell()
f.seek(0); f.read(4); n = struct.unpack("<I", f.read(4))[0]
t = f.read(n*8)
ent = [struct.unpack("<II", t[i*8:i*8+8]) for i in range(n)]
last_end = max(o+s for o, s in ent)
f.seek(last_end); tail = f.read(total-last_end); f.close()
start = 1068
grid = []
for r in range((len(tail)-start)//48):
    rec = tail[start+48*r:start+48*r+48]
    nm = rec[0:44].split(b"\x00")[0].decode("latin1")
    grid.append(nm.replace(".adx", "") if nm.endswith(".adx") else "")
print(f"网格记录={len(grid)} 有条目={n} 有名字={sum(1 for x in grid if x)}")
common_pc = set(pc)
print(f"PC 有 {len(pc)} 个 ID；网格里出现且 PC 也有的 ID: {sum(1 for x in grid if x in common_pc)}")

def score(shift):
    errs = []
    for r, nm in enumerate(grid):
        if not nm or nm not in pc: continue
        e = r + shift
        if not (0 <= e < n) or e not in sec: continue
        a, b = sec[e], pc[nm]
        if b > 0.2 and a > 0.2:
            errs.append(abs(a-b)/b)
    if not errs: return None
    return len(errs), statistics.median(errs), sum(1 for x in errs if x < 0.05)/len(errs)

print(f"\n{'shift':>6}{'n':>7}{'中位相对误差':>14}{'<5%误差比例':>14}")
best = None
for s in range(-45, 46):
    r = score(s)
    if r:
        if s % 5 == 0 or (best is None or r[1] < best[1][1]):
            print(f"{s:>6}{r[0]:>7}{r[1]:>14.4f}{r[2]:>14.0%}")
        if best is None or r[1] < best[1][1]:
            best = (s, r)
print(f"\n最佳 shift={best[0]}  n={best[1][0]} 中位相对误差={best[1][1]:.4f} <5%比例={best[1][2]:.0%}")
