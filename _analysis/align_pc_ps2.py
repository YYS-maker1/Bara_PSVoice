"""align_pc_ps2.py — 用「剧本位置对齐」给 PC 台词补上语音 ID。

思路：同一章里 PC 与 PS2 的记录顺序基本平行。
  1. 取 PC 的台词序列、PS2 的有语音记录序列；
  2. 用完全相同（归一化后）的句子做锚点（difflib）；
  3. 锚点之间的空档：数量相同就按顺序 1:1 配对，数量不同就按顺序截断配对。

输出 pc_align.tsv：chapter  PC文本  PS2语音ID  PS2记录号  配对方式(anchor/gap)
"""
import sys, os, re, difflib, collections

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


def kana_ratio(s):
    if not s:
        return 0.0
    k = sum(1 for c in s if "\u3040" <= c <= "\u30ff")
    return k / len(s)


def main():
    # PS2 有语音的记录，按章、按记录号排序
    ps2 = collections.defaultdict(list)
    for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file" or not p[4]:
            continue
        ps2[p[0]].append((int(p[1]), p[4], p[6].replace("\\n", "\n")))

    out = []
    files = sorted(f for f in os.listdir(SPT) if f.endswith(".spt") and f[:4].isdigit())
    stat = collections.Counter()
    for f in files:
        ch = f[:4]
        recs = [t for t in pc_texts(os.path.join(SPT, f))]
        # 只要台词（最后一行以「开头）
        seq = []
        for t in recs:
            parts = [x for x in t.split("\r\n") if x.strip()]
            if not parts:
                continue
            if not parts[-1].lstrip().startswith(("「", "（", "『")):
                continue
            seq.append(norm(t))
        ref = sorted(ps2.get(ch, []))
        if not ref or not seq:
            continue
        def body(s):
            k = s.find("「")
            return norm(s[k:] if k >= 0 else s)
        reftxt = [body(t) for (_r, _i, t) in ref]
        seqb = [body(s) for s in seq]
        sm = difflib.SequenceMatcher(a=seqb, b=reftxt, autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                for k in range(i2 - i1):
                    out.append((ch, seq[i1 + k], ref[j1 + k][1], ref[j1 + k][0], "anchor"))
                    stat["anchor"] += 1
            else:
                n = min(i2 - i1, j2 - j1)
                for k in range(n):
                    a = seq[i1 + k]
                    b_ = reftxt[j1 + k]
                    # 位置配对只接受"长度不悬殊"的
                    if len(a) and abs(len(a) - len(b_)) <= max(6, len(a) // 2):
                        out.append((ch, seq[i1 + k], ref[j1 + k][1], ref[j1 + k][0], "gap"))
                        stat["gap"] += 1
                    else:
                        stat["gap_reject"] += 1

    with open(os.path.join(A, "pc_align.tsv"), "w", encoding="utf-8", newline="\n") as fo:
        fo.write("chapter\tpc_text\tvoice_id\trec\tkind\n")
        for ch, t, vid, rc, kind in out:
            fo.write("%s\t%s\t%s\t%d\t%s\n" % (ch, t, vid, rc, kind))
    print("对齐结果: %s" % dict(stat))
    print("写出 pc_align.tsv（%d 行）" % len(out))


main()
