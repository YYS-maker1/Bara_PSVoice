"""offline_review.py — 不用游玩，直接从 PC 脚本算出"待确认"清单。

对每条 PC 台词：
  1. 在 map（PS2 键 + PC 键并集）里查，命中就跳过；
  2. 没命中的，在 PS2 记录里找 3 个最像的候选（4 字颗粒粗筛 + difflib）；
  3. 只有"最像的那条 >= 0.55"才进清单（否则大概率是复刻版新增、没有录音）。

输出：_analysis\离线待确认.md（按相似度从高到低） + offline_review.tsv
"""
import sys, os, re, collections, difflib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")

PUNCT = set("‐—―－")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,6}$")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def grams(s, n=4):
    return {s[i:i + n] for i in range(0, max(0, len(s) - n + 1))}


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
    keys = set()
    for line in open(os.path.join(GAME, "JPVoice.map"), encoding="utf-8"):
        p = line.split("\t")
        if p and p[0]:
            keys.add(p[0])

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
        recs.append((p[0], body, p[4], text.replace("\n", "")))
    print("候选记录 %d" % len(recs))

    gi = collections.defaultdict(list)
    for i, (ch, body, vid, tx) in enumerate(recs):
        for x in grams(body):
            gi[x].append(i)

    rows = []
    for f in sorted(x for x in os.listdir(os.path.join(GAME, "spt")) if x.endswith(".spt") and x[:4].isdigit()):
        ch = f[:4]
        for t in pc_texts(os.path.join(GAME, "spt", f)):
            parts = [x for x in t.split("\r\n") if x.strip()]
            if not parts or not parts[-1].lstrip().startswith(("「", "（", "『")):
                continue
            full = norm(t)
            body = full
            if NAME.match(parts[0].strip()) and len(parts) > 1:
                body = norm("".join(parts[1:]))
            if full in keys or body in keys:
                continue
            if len(body) < 6:
                continue
            # 候选
            cnt = collections.Counter()
            for x in grams(body):
                for i in gi.get(x, ()):
                    if recs[i][0] == ch:
                        cnt[i] += 1
            best = []
            for i, c in cnt.most_common(8):
                r = difflib.SequenceMatcher(a=body, b=recs[i][1]).ratio()
                best.append((r, recs[i]))
            best.sort(key=lambda z: -z[0])
            if best and best[0][0] >= 0.55:
                rows.append((ch, t, best[:3]))

    rows.sort(key=lambda z: -z[2][0][0])
    print("待确认台词 %d 条（最像候选 >= 0.55）" % len(rows))

    out = ["# 离线待确认清单（不需要游玩）", "",
           "PC 脚本里没有对应语音的台词，按「最像候选」的相似度从高到低排列。",
           "确认后我写进手工映射表，优先级最高。", "",
           "| 章 | 相似度 | PC 台词 | 候选1 | 候选2 | 候选3 |",
           "|---|---:|---|---|---|---|"]
    tsv = ["chapter\tsim\tpc_text\tcand1_id\tcand1_text\tcand2_id\tcand2_text\tcand3_id\tcand3_text\tpick"]
    for ch, t, best in rows:
        def cell(c):
            return "`%s` %s" % (c[1][2], c[1][3][:30]) if c else ""
        out.append("| %s | %.2f | %s | %s | %s | %s |" % (
            ch, best[0][0], t.replace("\r\n", ""),
            cell(best[0]), cell(best[1] if len(best) > 1 else None),
            cell(best[2] if len(best) > 2 else None)))
        row = [ch, "%.2f" % best[0][0], t.replace("\r\n", "")]
        for j in range(3):
            if j < len(best):
                row += [best[j][1][2], best[j][1][3][:40]]
            else:
                row += ["", ""]
        row.append("")
        tsv.append("\t".join(row))

    open(os.path.join(A, "离线待确认.md"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    open(os.path.join(A, "offline_review.tsv"), "w", encoding="utf-8", newline="\n").write("\n".join(tsv) + "\n")
    print("写出 离线待确认.md / offline_review.tsv")


main()
