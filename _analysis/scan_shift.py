"""scan_shift.py — 扫"编号差一位"这类选错。

对每一行答案，比较 PC 台词与所选编号的 PS 文本；如果相似度低，再看看编号
前后 ±2 里有没有明显更像的（高 0.15 以上）。重合度接近 1.00 的基本就是数错行。

用法: python _analysis/scan_shift.py 0406 "_answer/scene_0406.tsv" [--fix 输出.tsv]
"""
import difflib
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os

A = os.path.dirname(os.path.abspath(__file__))


def flat(s):
    return (s or "").replace("\u23ce", "").replace("\n", "").replace("\r", "") \
                    .replace("\u3000", "").replace(" ", "")


def body(s):
    k = (s or "").find("「")
    return flat(s[k:] if k >= 0 else s)


def sim(a, b):
    a, b = body(a), body(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.95
    return difflib.SequenceMatcher(a=a, b=b, autojunk=False).ratio()


def load(ch):
    h = open(os.path.join(A, "quiz3", "%s.html" % ch), encoding="utf-8").read()
    d = json.loads(re.search(r"const DATA = (\{.*?\});", h, re.S).group(1))
    return {r["n"]: r for r in d["ps"] if r.get("n")}


def main():
    ch, src = sys.argv[1], sys.argv[2]
    fix = None
    if "--fix" in sys.argv:
        fix = sys.argv[sys.argv.index("--fix") + 1]
    byn = load(ch)
    lines = open(src, encoding="utf-8").read().split("\n")
    out, flags = [], []
    for line in lines:
        c = line.split("\t")
        if len(c) > 8 and c[0] == ch and c[5].strip().isdigit():
            n = int(c[5].strip())
            p = byn.get(n)
            if p:
                s = sim(c[4], p["text"])
                if s < 0.85:
                    best = None
                    for k in (n - 2, n - 1, n + 1, n + 2):
                        q = byn.get(k)
                        if not q:
                            continue
                        s2 = sim(c[4], q["text"])
                        if s2 > s + 0.15 and (best is None or s2 > best[1]):
                            best = (k, s2, q)
                    if best and best[1] >= 0.90:
                        flags.append((c[3], c[4], n, p["text"], best))
                        if fix:
                            k, s2, q = best
                            c[5] = str(k)
                            c[6] = str(q["rec"])
                            c[7] = q["vid"]
                            c[8] = q["text"]
                            c[9] = "1"
                            line = "\t".join(c)
        out.append(line)
    print("疑似差一位/选错：%d 处" % len(flags))
    for pc, pc_t, n, ps_t, best in flags:
        print("  PC%-5s %s" % (pc, pc_t[:40]))
        print("     现在 #%-4d %s" % (n, ps_t[:40]))
        print("     更像 #%-4d %s (%.2f)" % (best[0], best[2]["text"][:40], best[1]))
    if fix:
        open(fix, "w", encoding="utf-8", newline="\n").write("\n".join(out))
        print("已写出修正版 %s" % fix)
    return 0


if __name__ == "__main__":
    sys.exit(main())
