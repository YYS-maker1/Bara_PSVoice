r"""skipped_context.py — 把问卷里"跳过"的句子，连上下文（前后各一句）和候选一起列出来。"""
import sys, os, re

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


# 问卷里选"跳过"的
skipped = []
for line in open(os.path.join(A, "choices.tsv"), encoding="utf-8"):
    p = line.rstrip("\r\n").split("\t")
    if len(p) >= 3 and p[2].strip() == "-":
        skipped.append((p[0], p[1]))
print("跳过 %d 条" % len(skipped))

# 候选（从 offline_review.tsv）
cands = {}
for line in open(os.path.join(A, "offline_review.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 5 or p[0] == "chapter":
        continue
    cs = []
    for j in (3, 5, 7):
        if j + 1 < len(p) and p[j]:
            cs.append((p[j], p[j + 1]))
    cands[p[2]] = (float(p[1]), cs)

# PC 章节文本（用于上下文）
ctx = {}
for f in sorted(x for x in os.listdir(SPT) if x.endswith(".spt") and x[:4].isdigit()):
    ch = f[:4]
    seq = []
    for t in pc_texts(os.path.join(SPT, f)):
        parts = [x for x in t.split("\r\n") if x.strip()]
        if parts and parts[-1].lstrip().startswith(("「", "（", "『")):
            seq.append(t.replace("\r\n", ""))
    ctx[ch] = seq

out = ["# 你标了「跳过」的台词（带上下文）", ""]
for ch, pc in skipped:
    seq = ctx.get(ch, [])
    idx = next((i for i, s in enumerate(seq) if s == pc), None)
    prev1 = seq[idx - 1] if idx not in (None, 0) else ""
    next1 = seq[idx + 1] if idx is not None and idx + 1 < len(seq) else ""
    sim, cs = cands.get(pc, (0.0, []))
    out.append("### %s 章 · 相似度 %.2f" % (ch, sim))
    out.append("- 前一句：%s" % (prev1[:60] if prev1 else "（无）"))
    out.append("- **这一句：%s**" % pc)
    out.append("- 后一句：%s" % (next1[:60] if next1 else "（无）"))
    for i, (cid, ctext) in enumerate(cs, 1):
        out.append("- 候选%d `%s` %s" % (i, cid, ctext[:56]))
    out.append("")

open(os.path.join(A, "跳过明细.md"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print("写出 跳过明细.md")
