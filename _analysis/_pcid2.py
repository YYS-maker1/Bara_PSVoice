import collections, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT=r"D:\Cyc Rose\Bara_re"
chs={f[:4] for f in os.listdir(os.path.join(ROOT,"spt")) if f.endswith(".spt") and f[:4].isdigit()}
print("spt 章:", sorted(chs))
ids=[]
for l in open(os.path.join(ROOT,"nya","scenevoice.xtx"),encoding="cp932",errors="replace"):
    s=l.strip()
    if s.startswith("@sc"):
        p=s[3:].split()
        if p and re.fullmatch(r"\d{4,8}[a-z]?", p[0]): ids.append(p[0])
print("PC 数字场景标识 %d 个" % len(ids))
cand=collections.Counter()
for i in ids:
    d="".join(c for c in i if c.isdigit())
    if len(d)>=4:
        cand[d[:4]]+=1; cand[d[2:4]+d[0:2]]+=1
print("\n前四位直接当章号，能对上的:", sorted({k for k in cand if k in chs}))
print("前两位后两位交换后能对上的:", sorted({k for k in cand if k in chs and k not in {d[:4] for d in [k]}})[:10])
# 反查：哪些 PC 场景标识的前四位落在 spt 章集合里
hit=collections.Counter(i[:4] for i in ids if i[:4] in chs)
print("\nPC 场景标识前四位 == spt 章 的分布:", hit.most_common(12), " 合计", sum(hit.values()), "/", len(ids))
