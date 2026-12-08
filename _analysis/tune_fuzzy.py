"""tune_fuzzy.py — 用已知配对当考题，测模糊匹配的准确率，定阈值。

考题：map 里精确命中的 (PC文本 → ID) 大约 1.3 万条。
做法：随机抽 N 条，把它的 ID 藏起来，用"颗粒粗筛 + difflib"找最佳候选，
      看候选 ID 是否等于真值，并按相似度分桶统计准确率。
"""
import sys, os, re, random, collections, difflib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")

PUNCT = set("‐—―－")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def grams(s, n=4):
    return {s[i:i + n] for i in range(0, max(0, len(s) - n + 1))}


# PS2 记录：(chapter, body, id)
recs = []
for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 7 or p[0] == "file" or not p[4]:
        continue
    text = p[6].replace("\\n", "\n")
    k = text.find("「")
    body = norm(text[k:] if k >= 0 else text)
    if len(body) < 6:
        continue
    recs.append((p[0], body, p[4]))
print("候选记录 %d 条" % len(recs))

gi = collections.defaultdict(list)
gb = []
for i, (ch, body, vid) in enumerate(recs):
    g = grams(body)
    gb.append(g)
    for x in g:
        gi[x].append(i)

random.seed(7)
sample = random.sample(range(len(recs)), 400)
buckets = collections.defaultdict(lambda: [0, 0])
for i in sample:
    ch, body, vid = recs[i]
    cnt = collections.Counter()
    for x in grams(body):
        for j in gi.get(x, ()):
            if recs[j][0] == ch and j != i:
                cnt[j] += 1
    best = (0.0, None)
    for j, c in cnt.most_common(10):
        r = difflib.SequenceMatcher(a=body, b=recs[j][1]).ratio()
        if r > best[0]:
            best = (r, recs[j][2])
    if best[1] is None:
        continue
    b = round(best[0], 1)
    buckets[b][1] += 1
    if best[1] == vid:
        buckets[b][0] += 1

print("\n相似度桶  正确/总数  准确率")
for b in sorted(buckets):
    ok, tot = buckets[b]
    print("  %.1f      %3d/%-3d   %5.1f%%" % (b, ok, tot, 100 * ok / tot))
tot_ok = sum(v[0] for v in buckets.values())
tot = sum(v[1] for v in buckets.values())
print("\n总体：%d/%d = %.1f%%" % (tot_ok, tot, 100 * tot_ok / tot))
for th in (0.7, 0.75, 0.8, 0.85, 0.9):
    ok = sum(v[0] for k, v in buckets.items() if k >= th)
    tt = sum(v[1] for k, v in buckets.items() if k >= th)
    if tt:
        print("  阈值 %.2f：覆盖 %d 条，准确率 %.1f%%" % (th, tt, 100 * ok / tt))
