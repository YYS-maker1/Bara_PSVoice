import re, os, sys, bisect
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
REC = re.compile(r"^(\d+)\t([A-Z0-9\-]+)\t(-?\d+)\t(.*)$")
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
def norm(s): return "".join(c for c in s if c not in DROP)
recs = {}
for line in open(ROOT + r"\JPVoice.recs", encoding="utf-8"):
    if line.startswith("#"): continue
    c = line.rstrip("\n").split("\t")
    if len(c) >= 3: recs.setdefault((int(c[0]), int(c[1])), set()).add(c[2])
p = os.path.join(os.environ.get("TEMP", "."), "JPVoice.log")
ev = []
for s in open(p, encoding="utf-8", errors="replace"):
    m = REC.match(s.rstrip("\n"))
    if not m: continue
    ev.append((m.group(2), m.group(4)))
lineidx = [i for i, (k, _) in enumerate(ev) if k == "LINE"]
ok = bad = novid = rec2 = 0
out = []
for i, (k, rest) in enumerate(ev):
    if k != "REC2": continue
    rec2 += 1
    d = dict(re.findall(r"(\w+)=(\S+)", rest))
    chap, rec, vid = int(d.get("chap", 0)), int(d.get("rec", -1)), d.get("vid", "-")
    pos = bisect.bisect_left(lineidx, i)
    neigh = []
    for j in (pos - 2, pos - 1, pos, pos + 1):
        if 0 <= j < len(lineidx):
            neigh.append(ev[lineidx[j]][1])
    exps = recs.get((chap, rec), set())
    good = False
    for t in neigh:
        got = norm(t)
        if any(got and (e in got or got in e or norm(e) == got) for e in exps):
            good = True; break
    if good: ok += 1
    else:
        bad += 1; out.append((chap, rec, vid, neigh, list(exps)[:2]))
    if vid == "-": novid += 1
print("REC2 %d: ok %d / bad %d, no-vid %d" % (rec2, ok, bad, novid))
print("\n== 可疑 ==")
for chap, rec, vid, neigh, exps in out:
    print("  ch%-4d rec%-5d %-9s 邻:%s" % (chap, rec, vid, " | ".join(x[:14] for x in neigh)))
    for e in exps: print("       recs:%s" % e[:40])