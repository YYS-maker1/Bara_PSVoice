import re, os, sys, glob
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
REC = re.compile(r"^(\d+)\t([A-Z0-9\-]+)\t(-?\d+)\t(.*)$")
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}(?=「|『)")


def norm(s):
    return "".join(c for c in s if c not in DROP)


idx = {}
for f in sorted(glob.glob(ROOT + r"\_answer\scene_*.tsv")):
    ch = os.path.basename(f)[6:10]
    with open(f, encoding="utf-8", errors="replace") as fh:
        fh.readline()
        for ln in fh:
            c = ln.rstrip("\n").split("\t")
            if len(c) < 9 or not c[4]:
                continue
            t = c[4].replace("⏎", "")
            for k in {norm(t), norm(NAME.sub("", t))}:
                if len(k) >= 2:
                    idx.setdefault(k, []).append((ch, c[3], c[7]))

log = sys.argv[1] if len(sys.argv) > 1 else ROOT + r"\_analysis\记录号_VM日志_run3.log"
frags = []          # [(y, text)]  来自 CMPTXT，前面紧邻的 COMPOSE 给 y
last_y = None
for s in open(log, encoding="utf-8", errors="replace"):
    m = REC.match(s.rstrip("\n"))
    if not m:
        continue
    k, rest = m.group(2), m.group(4)
    if k == "COMPOSE":
        d = dict(re.findall(r"(\w+)=(\S+)", rest))
        last_y = d.get("a4")
    elif k == "CMPTXT":
        frags.append((last_y, rest))

# 最近窗口去重：同一页每帧都会重合成一次，序列是 A,B,A,B…，连续去重压不掉
RECENT = 6
dedup = []
for y, t in frags:
    n = norm(t)
    if any(norm(p) == n for _, p in dedup[-RECENT:]):
        continue
    dedup.append((y, t))
# 只留正文（跳过场景列表那种短片名）
body = [(y, t) for y, t in dedup if len(norm(t)) >= 5]
print("日志 %s：CMPTXT %d 条 → 去重后 %d（正文 %d）" % (
    os.path.basename(log), len(frags), len(dedup), len(body)))

hit = 0
used = 0
i = 0
while i < len(body):
    got = None
    for n in (1, 2, 3, 4):
        if i + n > len(body):
            break
        joined = "".join(t for _, t in body[i:i + n])
        for cand in (joined, joined.lstrip("「『"), joined.strip("「」『』")):
            c = idx.get(norm(cand))
            if c:
                got = (n, c, joined)
                break
        if got:
            break
    if got:
        n, c, joined = got
        hit += 1
        used += n
        print("  OK  %-34s → 章%s pc_no=%-5s vid=%s%s" % (
            joined[:34], c[0][0], c[0][1], c[0][2] or "-",
            "" if len(c) == 1 else " (同句%d)" % len(c)))
        i += n
    else:
        print("  --  %s" % body[i][1][:40])
        i += 1

print("\n命中 %d 段（吃掉 %d 个片段，共 %d）" % (hit, used, len(body)))
