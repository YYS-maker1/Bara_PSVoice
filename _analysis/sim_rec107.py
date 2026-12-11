# -*- coding: utf-8 -*-
"""离线复算记录号通道的"全文精确档"：拿游戏日志里的 compose 原文按顺序喂一遍，
   看 RecPick 的两处改动（hint 章回退 / exact 档允许同章多条）能不能把
   0107 的 2870/2871 认回来。"""
import sys, io, re, collections

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
LOG = r"C:\Users\Cecil\AppData\Local\Temp\JPVoice.game-20261211-001842.log"

PUNCT = set("…―—‐－　 \t")          # NormSeg 去掉的东西
def norm(s):
    out = []
    for ch in s:
        if ch in PUNCT:
            continue
        out.append(ch)
    return "".join(out)

# recs: key -> [(chap, rec)]，只取全文档（recs 文件一行 = 一条记录的归一化全文）
by = collections.defaultdict(list)
rec2text = {}
for line in open(r"D:\Cyc Rose\Bara_re\JPVoice.recs", encoding="utf-8"):
    if line.startswith("#"):
        continue
    p = line.rstrip("\n").split("\t")
    if len(p) < 3:
        continue
    ch, rec, key = int(p[0]), int(p[1]), p[2]
    by[key].append((ch, rec))
    rec2text[(ch, rec)] = key

def pick(cands, prefer, hint, last, exact=True):
    """RecPick 的复刻"""
    def in_ch(pch):
        if pch <= 0:
            return None
        sel = [c for c in cands if c[0] == pch]
        if not sel:
            return None
        fwd = [c for c in sel if last < 0 or c[1] > last]
        if fwd:
            return min(fwd, key=lambda c: c[1])
        if len(sel) == 1 or exact:
            return min(sel, key=lambda c: c[1])
        return False                     # 放弃
    r = in_ch(prefer)
    if r is False:
        return None
    if r:
        return r
    if hint and hint != prefer:
        r = in_ch(hint)
        if r is False:
            return None
        if r:
            return r
    if len(cands) == 1:
        return cands[0]
    return None

lines = open(LOG, "rb").read().split(b"\n")
seq = []
for l in lines:
    s = l.rstrip(b"\r").decode("utf-8", "replace")
    if "\tCMPTXT\t" not in s:
        continue
    p = s.split("\t")
    try:
        n = int(p[0])
    except ValueError:
        continue
    seq.append((n, p[3]))

start = [i for i, (n, t) in enumerate(seq) if n >= 830000][0]
acc = []
lastrec = {}
prefer = 104
hint = 107
hits = miss = 0
for n, txt in seq[start:]:
    t = norm(txt)
    if not t or not re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", t):
        continue
    got = None
    for k in range(min(3, len(acc) + 1), 0, -1):
        buf = "".join(acc[len(acc) - (k - 1):]) + txt if k > 1 else txt
        key = norm(buf)
        cands = by.get(key)
        if not cands:
            continue
        got = pick(cands, prefer, hint, lastrec.get(prefer, lastrec.get(hint, -1)))
        if got:
            break
    if got:
        hits += 1
        prefer = got[0]
        lastrec[got[0]] = got[1]
        print("%8d  HIT  %3d:%-5d %s" % (n, got[0], got[1], txt[:40]))
    else:
        miss += 1
        print("%8d  ---- %s" % (n, txt[:40]))
    acc.append(txt)
    if len(acc) > 3:
        acc.pop(0)
print("\n全文档命中 %d / 未命中 %d（这一段 = 0107 宪実编）" % (hits, miss))
