r"""audit_scene.py — 审计：哪些映射的 PS2 记录号跑到"别的场景"去了。

方法：PC 每章台词按显示顺序排列，已映射的行带着 rec。
对每个映射行，找它在 PC 顺序里前后最近的锚点（也是已映射行），
若它的 rec 落在 [前锚点 rec, 后锚点 rec] 区间之外（留 margin），
就说明这句的语音是从另一个场景搬来的 —— 典型误配。
"""
import sys, os, re, collections, difflib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")
SPT = os.path.join(GAME, "spt")

PUNCT = set("‐—―－")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,6}$")
MARGIN = 40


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


def main():
    # PC 键 -> (id, rec)
    mp = {}
    for line in open(os.path.join(GAME, "JPVoice.map"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 5 and p[4].lstrip("-").isdigit():
            mp[(p[0], int(p[4]))] = p[1]
    mp_by_key = collections.defaultdict(list)
    for line in open(os.path.join(GAME, "JPVoice.map"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 5 and p[4].lstrip("-").isdigit():
            mp_by_key[p[0]].append((int(p[4]), p[1]))

    ps2 = collections.defaultdict(dict)
    for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file" or not p[4]:
            continue
        ps2[p[0]][int(p[1])] = p[6].replace("\\n", "")

    bad = []
    total = 0
    for f in sorted(x for x in os.listdir(SPT) if x.endswith(".spt") and x[:4].isdigit()):
        ch = f[:4]
        seq = []
        for t in pc_texts(os.path.join(SPT, f)):
            parts = [x for x in t.split("\r\n") if x.strip()]
            if not parts or not parts[-1].lstrip().startswith(("「", "（", "『")):
                continue
            full = norm(t)
            body = body_of(t)
            cand = mp_by_key.get(full) or mp_by_key.get(body)
            rec = None
            if cand:
                # 本章优先
                c2 = [c for c in cand if c[0] >= 0]
                rec = c2[0][0] if c2 else cand[0][0]
            seq.append((t.replace("\r\n", ""), rec))
        anchor_idx = [i for i, (_t, r) in enumerate(seq) if r is not None]
        if len(anchor_idx) < 3:
            continue
        # 单调化：只保留 rec 递增的锚点，避免分支造成的抖动
        mono = []
        last = -1
        for i in anchor_idx:
            r = seq[i][1]
            if r > last:
                mono.append(i)
                last = r
        for k in range(len(mono) - 1):
            i0, i1 = mono[k], mono[k + 1]
            r0, r1 = seq[i0][1], seq[i1][1]
            for m in range(i0 + 1, i1):
                r = seq[m][1]
                total += 1
                if r is None:
                    continue
                if r < r0 - MARGIN or r > r1 + MARGIN:
                    bad.append((ch, seq[m][0], r, r0, r1))

    print("审计 %d 条已映射行，其中记录号跳出前后锚点区间的 **%d 条**" % (total, len(bad)))
    out = ["# 场景错配审计", "",
           "记录号落在前后锚点区间之外（±%d）的映射，可能是配到了别的场景。" % MARGIN, ""]
    bych = collections.Counter(b[0] for b in bad)
    print("按章:", dict(sorted(bych.items())))
    for ch, t, r, r0, r1 in bad[:60]:
        out.append("- `%s` rec=%d（锚点区间 %d..%d） %s" % (ch, r, r0, r1, t[:50]))
    open(os.path.join(A, "场景错配审计.md"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    print("写出 场景错配审计.md")


main()
