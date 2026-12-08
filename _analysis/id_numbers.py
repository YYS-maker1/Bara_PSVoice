import sys, re, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv", encoding="utf-8").read().splitlines()
cur = None
data = collections.defaultdict(lambda: {"TXT": [], "ID": []})
for r in rows:
    if r.startswith("#") or r.startswith("file"):
        continue
    f, kind, pos, val = r.split("\t")
    if kind == "TXT":
        data[f]["TXT"].append(val)
    else:
        data[f]["ID"].append(val)

for f in sorted(data):
    ids = data[f]["ID"]
    ntxt = len(data[f]["TXT"])
    nums = []
    pref = collections.Counter()
    for v in ids:
        m = re.match(r'^(..)(\d\d)(\d{4})$', v)
        if not m:
            continue
        pref[m.group(1) + m.group(2)] += 1
        nums.append(int(m.group(3)))
    if not nums:
        print(f"{f}: 无可用 ID"); continue
    print(f"{f}: 文本 {ntxt}, ID {len(ids)}, 编号范围 {min(nums)}..{max(nums)}, "
          f"唯一 {len(set(nums))}, 前缀 {pref.most_common(4)}")
