r"""scene_align.py — 在锚点之间做序列对齐，补出"改词"的 PC 台词。

锚点 = 已经精确匹配上的 (PC 位置 → PS2 记录号)，可靠性高。
每两个相邻锚点之间是一小段"剧情片段"，PC 可能多几句、PS2 可能多几条，
用 Needleman-Wunsch 动态规划做带间隙的对齐，打分用文本相似度。

输出 scene_pairs.tsv：chapter pc_text voice_id rec sim
"""
import sys, os, re, collections, difflib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")
SPT = os.path.join(GAME, "spt")

PUNCT = set("‐—―－")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,6}$")
GAP = -0.35          # 开一个间隙的代价
EXT = -0.12          # 延长间隙的代价


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def body_of(s):
    k = s.find("「")
    return norm(s[k:] if k >= 0 else s)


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


def sim(a, b):
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return difflib.SequenceMatcher(a=a, b=b).ratio()


def align(pcs, refs):
    """Needleman-Wunsch；pcs/refs 是归一化文本列表；返回 [(i,j,score)]"""
    n, m = len(pcs), len(refs)
    NEG = -1e9
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    bt = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dp[i][0] = GAP + EXT * (i - 1)
        bt[i][0] = 1
    for j in range(1, m + 1):
        dp[0][j] = GAP + EXT * (j - 1)
        bt[0][j] = 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = sim(pcs[i - 1], refs[j - 1])
            diag = dp[i - 1][j - 1] + (s * 2.0 - 0.6)     # 相似度低于 0.3 就亏
            up = dp[i - 1][j] + EXT
            left = dp[i][j - 1] + EXT
            best, b = diag, 0
            if up > best:
                best, b = up, 1
            if left > best:
                best, b = left, 2
            dp[i][j] = best
            bt[i][j] = b
    out = []
    i, j = n, m
    while i > 0 and j > 0:
        b = bt[i][j]
        if b == 0:
            out.append((i - 1, j - 1, sim(pcs[i - 1], refs[j - 1])))
            i -= 1; j -= 1
        elif b == 1:
            i -= 1
        else:
            j -= 1
    out.reverse()
    return out


def main():
    # 锚点：PC 键 -> rec（用 PC 键 map）
    cur = {}
    for line in open(os.path.join(A, "JPVoice.map.B-pckeyed"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 5:
            cur[p[0]] = int(p[4])

    ps2 = collections.defaultdict(list)
    for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file" or not p[4]:
            continue
        ps2[p[0]].append((int(p[1]), p[4], p[6].replace("\\n", "")))
    for ch in ps2:
        ps2[ch].sort()

    pairs = []
    stat = collections.Counter()
    for f in sorted(x for x in os.listdir(SPT) if x.endswith(".spt") and x[:4].isdigit()):
        ch = f[:4]
        ref = ps2.get(ch, [])
        if not ref:
            continue
        pcs = []
        for t in pc_texts(os.path.join(SPT, f)):
            parts = [x for x in t.split("\r\n") if x.strip()]
            if not parts or not parts[-1].lstrip().startswith(("「", "（", "『")):
                continue
            full = norm(t)
            body = body_of(t)
            rec = cur.get(full) or cur.get(body)
            pcs.append((t.replace("\r\n", ""), body, rec))
        if not pcs:
            continue

        # 锚点，保证记录号单调
        anchor = []
        lastrec = -1
        for i, (_t, _b, r) in enumerate(pcs):
            if r is not None and r > lastrec:
                anchor.append((i, r))
                lastrec = r
        if len(anchor) < 2:
            continue
        bounds = [(-1, -1)] + anchor + [(len(pcs), 10 ** 9)]
        for k in range(len(bounds) - 1):
            i0, r0 = bounds[k]
            i1, r1 = bounds[k + 1]
            seg = [(i, pcs[i]) for i in range(i0 + 1, i1) if pcs[i][2] is None]
            cand = [(r, vid, tx) for (r, vid, tx) in ref if r0 < r < r1]
            if not seg or not cand or len(seg) > 12 or len(cand) > 12:
                continue
            al = align([s[1][1] for s in seg], [body_of(c[2]) for c in cand])
            for (a, b, sc) in al:
                if sc < 0.45:
                    stat["low_sim"] += 1
                    continue
                ii = seg[a][0]
                pairs.append((ch, seg[a][1][0], cand[b][1], cand[b][0], sc))
                stat["paired"] += 1

    with open(os.path.join(A, "scene_pairs.tsv"), "w", encoding="utf-8", newline="\n") as fo:
        fo.write("chapter\tpc_text\tvoice_id\trec\tsim\n")
        for ch, t, vid, rc, sc in pairs:
            fo.write("%s\t%s\t%s\t%d\t%.3f\n" % (ch, t, vid, rc, sc))
    print("段内对齐补出 %d 条（相似度不足丢弃 %d）" % (stat["paired"], stat["low_sim"]))
    sims = sorted(p[4] for p in pairs)
    if sims:
        import statistics
        print("相似度：中位 %.2f / 均值 %.2f / 最低 %.2f"
              % (statistics.median(sims), sum(sims) / len(sims), sims[0]))


main()
