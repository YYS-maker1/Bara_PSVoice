import collections, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
t=open(r"D:\Cyc Rose\Bara_re\nya\scenevoice.xtx",encoding="cp932",errors="replace").read()
lines=t.splitlines()
sec=None; secs=collections.OrderedDict(); cur=[]
for l in lines:
    s=l.strip()
    if not s: continue
    if s.startswith("[") and s.endswith("]"):
        sec=s[1:-1]; secs[sec]=[]
        continue
    if s.startswith("@sc") and sec:
        secs[sec].append(s[3:])
print("章节(人物配对) 数:", len(secs))
for k,v in secs.items():
    print("  [%s] %d 条" % (k, len(v)))
ids=[]
for k,v in secs.items():
    for e in v:
        ids.append(e.split(None,1)[0] if e.split() else "")
num=[i for i in ids if re.fullmatch(r"\d{4,8}", i)]
name=[i for i in ids if not re.fullmatch(r"\d{4,8}", i)]
print("\n场景标识: 数字 %d 个, 名字 %d 个" % (len(num), len(name)))
print("数字样例:", collections.Counter(i[:4] for i in num).most_common(12))
print("名字样例:", name[:12])
