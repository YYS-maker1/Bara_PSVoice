import collections, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT=r"D:\Cyc Rose\Bara_re"
print("spt 文件:", sorted(os.listdir(os.path.join(ROOT,"spt")))[:40])
for v in ("ps2","psp"):
    d=os.path.join(ROOT,"_analysis","scene_text",v)
    print(v, "章:", sorted(x.split(".")[0] for x in os.listdir(d)))
# 找"手記/手記/月村" 出现在哪些文本里
for v in ("pc","ps2","psp"):
    d=os.path.join(ROOT,"_analysis","scene_text",v)
    hits=collections.Counter()
    for f in os.listdir(d):
        t=open(os.path.join(d,f),encoding="utf-8",errors="replace").read()
        if "手記" in t or "手記" in t: hits[f]+=t.count("手記")
        if "月村" in t: hits[f+"(月村)"]+=1
    print(v, "含 手記/月村 的文件:", hits.most_common(8))
