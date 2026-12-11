"""验证 2：用行记录直接配对后，检查 字数/时长 是否紧致"""
import sys, statistics, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

dur = {}
for line in open(r"D:\Cyc Rose\Bara_re\_analysis\id_dur.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) == 3 and p[2] and p[2] != "seconds":
        dur[p[0]] = float(p[2])

def body(s):
    t = s.replace("\\n", "").replace("\u3000", " ").strip()
    if "「" in t:
        t = t.split("「", 1)[1]
    t = t.replace("」", "")
    return re.sub(r"\s+", "", t)

rows = []
for line in open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pairs.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 7 or p[0] == "file":
        continue
    f, rec, pos, no, vid, txtpos, text = p[0], p[1], p[2], p[3], p[4], p[5], p[6]
    if not vid or not text:
        continue
    if vid not in dur:
        continue
    d = dur[vid]
    b = body(text)
    if d < 0.2 or not b:
        continue
    rows.append((len(b) / d, f, rec, vid, d, len(b), text[:40]))

arr = sorted(r[0] for r in rows)
n = len(arr)
q = lambda f: arr[min(n - 1, int(n * f))]
print(f"配对样本 n={n}")
print(f"字/秒: 中位={statistics.median(arr):.2f}  5%={q(.05):.2f}  25%={q(.25):.2f}  75%={q(.75):.2f}  95%={q(.95):.2f}")
for lo, hi in ((2, 10), (3, 9), (4, 8), (5, 7.5)):
    print(f"  落在 {lo}..{hi}: {sum(1 for x in arr if lo <= x <= hi)/n:.1%}")

print("\n--- 最不合理（太快）10 条 ---")
for r in sorted(rows, reverse=True)[:10]:
    print(f"  {r[0]:>6.1f}字/s {r[3]} {r[4]:>5.2f}s {r[5]:>3}字  {r[6]}")
print("\n--- 最不合理（太慢）10 条 ---")
for r in sorted(rows)[:10]:
    print(f"  {r[0]:>6.2f}字/s {r[3]} {r[4]:>5.2f}s {r[5]:>3}字  {r[6]}")
