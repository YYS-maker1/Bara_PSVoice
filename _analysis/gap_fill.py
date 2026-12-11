"""gap_fill.py — 用锚点之间的顺序配对，补上"改词"的 PC 台词。

思路（不依赖游玩）：
  1. PC 每章的台词按显示顺序排列；
  2. 已经精确/模糊命中的行是锚点（带 PS2 记录号）；
  3. 相邻两个锚点之间：PC 有 k 句没命中、PS2 有 m 条记录没被用到，
     k == m 就按顺序 1:1 配对（局部顺序在两版之间是可靠的）；
  4. 配上的再要求两边文本长度不悬殊，否则丢弃。

输出 gap_pairs.tsv：chapter pc_text voice_id rec
"""
import sys, os, re, collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")
SPT = os.path.join(GAME, "spt")

PUNCT = set("‐—―－")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,6}$")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def pc_texts(path):
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    out, i, n = [], 0, len(b)
    while i < n:
        if b[i] in (0x0D, 0x0A) or b[i] >= 0x80 or 0x20 <= b[i] < 0x7F:
            j = i
            while j < n and (b[j] in (0x0D, 0x0A) or b[j] >= 0x80 or 0x20 <= b[j] < 0x7F):
                j += 1
            seg = b[i:j]
            if len(seg) >= 12 and b"\r\n" in seg:
                try:
                    t = seg.decode("cp932")
                except Exception:
                    t = None
                if t and re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", t):
                    k = t.find("\r\n")
                    if k > 0 and not re.fullmatch(r"[\u3040-\u30ff\u4e00-\u9fffA-Za-z]{1,6}", t[:k]):
                        t = t[k:]
                    for cut in (1, 2):
                        if len(t) > cut + 4 and (t[0].isascii() or 0xFF61 <= ord(t[0]) <= 0xFF9F):
                            if "\u3040" <= t[cut] <= "\u9fff":
                                t = t[cut:]
                                break
                    out.append(t)
            i = j
        i += 1
    return out


def main():
    # PC 键 -> (id, rec)，来自已经建好的 map（PC 文本为键的那套）
    cur = {}
    for line in open(os.path.join(A, "JPVoice.map.B-pckeyed"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 5:
            cur[p[0]] = (p[1], int(p[4]))

    # PS2 每章有语音的记录
    ps2 = collections.defaultdict(list)
    for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file" or not p[4]:
            continue
        ps2[p[0]].append((int(p[1]), p[4], p[6].replace("\\n", "")))

    pairs = []
    stat = collections.Counter()
    for f in sorted(x for x in os.listdir(SPT) if x.endswith(".spt") and x[:4].isdigit()):
        ch = f[:4]
        ref = sorted(ps2.get(ch, []))
        if not ref:
            continue
        recs = []
        for t in pc_texts(os.path.join(SPT, f)):
            parts = [x for x in t.split("\r\n") if x.strip()]
            if not parts or not parts[-1].lstrip().startswith(("「", "（", "『")):
                continue
            full = norm(t)
            body = full
            if NAME.match(parts[0].strip()) and len(parts) > 1:
                body = norm("".join(parts[1:]))
            got = cur.get(full) or cur.get(body)
            recs.append((body, got))

        used = {g[1] for (_b, g) in recs if g}
        # 锚点：已知记录号的位置
        anchors = [(i, g[1]) for i, (_b, g) in enumerate(recs) if g]
        anchors = [(i, r) for (i, r) in anchors if r > 0]
        if len(anchors) < 2:
            continue
        anchors.sort()
        bounds = [(-1, -1)] + anchors + [(len(recs), 10 ** 9)]
        for k in range(len(bounds) - 1):
            i0, r0 = bounds[k]
            i1, r1 = bounds[k + 1]
            pcs = [j for j in range(i0 + 1, i1) if not recs[j][1]]
            cand = [x for x in ref if r0 < x[0] < r1 and x[0] not in used]
            if not pcs or not cand or len(pcs) != len(cand):
                continue
            for j, c in zip(pcs, cand):
                a = recs[j][0]
                b = norm(c[2])
                if not a or not b:
                    continue
                if abs(len(a) - len(b)) > max(8, len(a) // 2):
                    stat["len_reject"] += 1
                    continue
                pairs.append((ch, recs[j][0], c[1], c[0]))
                used.add(c[0])
                stat["filled"] += 1

    with open(os.path.join(A, "gap_pairs.tsv"), "w", encoding="utf-8", newline="\n") as fo:
        fo.write("chapter\tpc_text\tvoice_id\trec\n")
        for ch, t, vid, rc in pairs:
            fo.write("%s\t%s\t%s\t%d\n" % (ch, t, vid, rc))
    print("顺序配对补上 %d 条（长度不符丢弃 %d）" % (stat["filled"], stat["len_reject"]))
    print("写出 gap_pairs.tsv")

    # 抽查：这些补上的配对，文本相似度分布
    import difflib
    sims = []
    for ch, t, vid, rc in pairs[:400]:
        for (r, i2, tx) in ps2[ch]:
            if r == rc:
                sims.append(difflib.SequenceMatcher(a=t, b=norm(tx)).ratio())
                break
    if sims:
        import statistics
        print("补上的配对文本相似度：中位 %.2f / 均值 %.2f" % (statistics.median(sims), sum(sims) / len(sims)))


main()
