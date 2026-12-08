import sys, re, statistics, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows = [r for r in open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv", encoding="utf-8").read().splitlines()
        if not r.startswith("#") and not r.startswith("file")]
per = collections.defaultdict(list)
for r in rows:
    f, k, p, v = r.split("\t")
    per[f].append((k, v))

def num(v):
    m = re.match(r'^(..)(\d\d)(\d{4})$', v)
    return int(m.group(3)) if m else None

for F in ("0106", "0102", "0304"):
    it = per[F]
    # 块 = [ID 组][文本段]
    blocks = []
    i = 0
    while i < len(it):
        if it[i][0] == "ID":
            ids = []
            while i < len(it) and it[i][0] == "ID":
                n = num(it[i][1])
                if n is not None:
                    ids.append(n)
                i += 1
            txt = 0
            while i < len(it) and it[i][0] == "TXT":
                txt += 1
                i += 1
            if ids and txt:
                blocks.append((ids, txt))
        else:
            i += 1
    print("=" * 60)
    print(f"{F}: 块数 {len(blocks)}")
    ratios = []
    for a in range(len(blocks) - 1):
        ids1, t1 = blocks[a]
        ids2, _ = blocks[a+1]
        d = ids2[0] - ids1[0]
        if 0 < d < 4000 and t1 > 0:
            ratios.append(d / t1)
    if ratios:
        print(f"  相邻块首号差 / 上一块文本数：中位 {statistics.median(ratios):.2f}, "
              f"均值 {statistics.mean(ratios):.2f}, n={len(ratios)}")
        hist = collections.Counter(round(r, 1) for r in ratios)
        print("  分布(前 10):", hist.most_common(10))
    # 块内：ID 数 vs 文本数
    ok = sum(1 for ids, t in blocks if len(ids) <= t)
    print(f"  块内 ID 数 ≤ 文本数 的比例: {ok}/{len(blocks)}")
    small = [(len(ids), t) for ids, t in blocks if len(ids) <= t][:12]
    print("  样例 (ID数, 文本数):", small)
