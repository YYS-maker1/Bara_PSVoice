import sys, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows = [r for r in open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv", encoding="utf-8").read().splitlines()
        if not r.startswith("#") and not r.startswith("file")]
F = "0106"
it = []
for r in rows:
    f, kind, pos, val = r.split("\t")
    if f == F:
        it.append((kind, val))

def speaker(txt):
    t = txt.replace("\\n", "\n")
    first = t.split("\n")[0].strip()
    if 1 <= len(first) <= 4 and not first.startswith("「"):
        return first
    return None

groups = []
texts, ids = [], []
mode = None
for kind, val in it:
    if kind == "TXT":
        if mode == "ID":
            if ids:
                groups.append((texts, ids)); texts, ids = [], []
            mode = "TXT"
        texts.append(val)
    else:
        mode = "ID"
        ids.append(val)
if ids:
    groups.append((texts, ids))
print("组数", len(groups), " 组内平均文本", sum(len(t) for t, i in groups)/max(1,len(groups)),
      " 平均ID", sum(len(i) for t, i in groups)/max(1,len(groups)))

co = collections.Counter()
for texts, ids in groups:
    spk = set(s for s in (speaker(t) for t in texts) if s)
    for p in set(v[:2] for v in ids):
        for s in spk:
            co[(p, s)] += 1
speakers = sorted(set(s for (p, s) in co))
prefs = sorted(set(p for (p, s) in co))
w = max(6, max(len(s) for s in speakers) + 2)
print("\n=== 前缀 × 说话人 共现 ===")
print(f"{'pfx':<5}" + "".join(f"{s:>{w}}" for s in speakers))
for p in prefs:
    print(f"{p:<5}" + "".join(f"{co[(p,s)]:>{w}}" for s in speakers))
print("\n每个前缀最佳对应说话人:")
for p in prefs:
    best = max(speakers, key=lambda s: co[(p, s)])
    tot = sum(co[(p, s)] for s in speakers)
    print(f"  {p} -> {best}  ({co[(p,best)]}/{tot})")
