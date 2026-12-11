import collections, json, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows=[l.rstrip("\n").split("\t") for l in open(r"D:\Cyc Rose\Bara_re\_answer\scene_match.tsv",encoding="utf-8")][1:]
# PS 侧清单（从 html 里取，保证和问卷一致）
h=open(r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.html",encoding="utf-8").read()
pages={p["pair"]:p for p in json.loads(re.search(r"const PAGES = (\[.*?\]);", h, re.S).group(1))}
claimed=collections.defaultdict(set); per=collections.defaultdict(lambda: {"pc":0,"fill":0})
for r in rows:
    if len(r)<6: continue
    pair=r[0]; per[pair]["pc"]+=1
    v=r[4].strip()
    if v.isdigit() and int(v)>0: claimed[pair].add(int(v)); per[pair]["fill"]+=1
print("%-14s %5s %5s %6s %6s" % ("配对","PS条","PC条","已对应","PS未认领"))
tot=collections.Counter()
for pair,pg in pages.items():
    nps=len(pg["ps"]); used=len(claimed.get(pair,set()))
    print("%-14s %5d %5d %6d %6d" % (pair, nps, per[pair]["pc"], used, nps-used))
    tot["ps"]+=nps; tot["pc"]+=per[pair]["pc"]; tot["used"]+=used
print("\n合计: PS %d 条, PC %d 条, 已认领 PS %d 条, 未被认领 %d 条" % (tot["ps"],tot["pc"],tot["used"],tot["ps"]-tot["used"]))
