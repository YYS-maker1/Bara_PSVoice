# -*- coding: utf-8 -*-
"""精确定位：因 CmpRecent(5s 同 src+hash 去重) 被吞掉的记录。
证据：相邻两个已记录块之间有 REC2 缺口，缺口里出现了 415 说话人名，
      且缺口只有一个条号、该条号在 JPVoice.recs 中存在；
      并且前 5 秒内已经显示过同样正文的块（CmpRecent 会吞掉第二条）。
"""
import collections, glob, importlib.util, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"; A = os.path.join(ROOT, "_analysis")
spec = importlib.util.spec_from_file_location("l2", os.path.join(A, "_q7_build_lines2.py"))
l2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(l2)
PUNCT = set(" \u3000\r\n\t「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★\"'")
def compact(s): return "".join(c for c in (s or "") if c not in PUNCT)

# recs 里有哪些条号 + 归一化文本变体
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
def rnorm(s): return "".join(c for c in (s or "") if c not in DROP)
rectexts = collections.defaultdict(set)
for line in open(os.path.join(ROOT, "JPVoice.recs"), encoding="utf-8"):
    if line.startswith("#"): continue
    p = line.rstrip("\n").split("\t")
    if len(p) >= 3 and p[0].isdigit():
        rectexts[(int(p[0]), int(p[1]))].add(rnorm(p[2]))
recs = set(rectexts)

def events(f):
    out = []
    for line in open(f, encoding="utf-8"):
        if line.startswith("#") or not line.strip(): continue
        p = line.rstrip("\n").split("\t")
        if len(p) < 3 or not p[0].isdigit(): continue
        out.append((int(p[0]), p[1], p[2], p[3] if len(p) > 3 else ""))
    return out

def gap_spks(blocks, evs):
    """返回被 parse_slice 丢弃的 415：位于相邻块缺口、gap>1 的事件。"""
    spks = [(t, pl.strip()) for (t, k, a4, pl) in evs if k == "CMPTXT" and a4 == "415" and pl.strip()]
    ttimes = sorted((tl, i) for i, b in enumerate(blocks) for tl in b["tlines"])
    ts = [x[0] for x in ttimes]
    starts = [b["t0"] for b in blocks]
    import bisect
    for (t, txt) in spks:
        j = bisect.bisect_left(ts, t)
        if j < len(ts) and ts[j] == t: continue
        dp = t - ts[j-1] if j > 0 else None
        dn = ts[j] - t if j < len(ts) else None
        if (dp is not None and dp <= 120 and (dn is None or dp <= dn)) or \
           (dn is not None and dn <= 120 and (dp is None or dn < dp)):
            continue
        k = bisect.bisect_right(starts, t) - 1
        if k < 0: continue
        if k + 1 < len(blocks):
            a = blocks[k]["rec"]; nb = blocks[k+1]["rec"]
            if a and nb and a[0] == nb[0] and nb[1] - a[1] > 1 and t < blocks[k+1]["t0"]:
                yield t, txt, k, blocks[k], blocks[k+1]

cand = []
for f in sorted(glob.glob(os.path.join(A, "quiz7", "scenes", "*.tsv"))):
    evs = events(f)
    blocks = l2.parse_slice(f)
    if not blocks: continue
    for (t, txt, k, a, b) in gap_spks(blocks, evs):
        ca, ra = a["rec"]; cb, rb = b["rec"]
        if ca != cb or rb - ra != 2: continue
        r = ra + 1
        if (ca, r) not in recs: continue
        # 前 5 秒内有同正文的块（CmpRecent 会吞掉第二条）
        hit = None
        for j in range(k, -1, -1):
            if blocks[j]["t0"] < t - 5200: break
            if rnorm(blocks[j]["text"]) in rectexts[(ca, r)]:
                hit = blocks[j]; break
        if hit:
            cand.append((os.path.basename(f), ca, r, txt, a["text"][:18], hit["text"][:18], t - hit["t0"]))
print("candidates:", len(cand))
for c in cand[:80]: print("  ", c)
print("by chapter:", dict(collections.Counter(c[1] for c in cand)))
