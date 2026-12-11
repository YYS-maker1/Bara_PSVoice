"""check_answer.py — 核对用户填好的 scene_<章>.tsv：找出「文本上明显对不上」的行。

比对方式：把 PC 台词和它引用的 PS 编号对应的原文都归一化（去标点/空白），
算 difflib 相似度 + 字符二元组重合率，取较小值当得分。低于阈值的列出来。

用法: python _analysis/check_answer.py 0103 [阈值]
"""
import collections
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = qb.ROOT
A = qb.A
PUNCT = re.compile(r"[\s\u3000「」『』（）()…‥。、，．・ー―‐—－~〜！？!?\"'“”‘’★☆◆◇■□▲△▼▽※＊*]+\s*")


def norm(s):
    s = PUNCT.sub("", s or "")
    return s


def bigrams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) > 1 else {s}


def sim(a, b):
    a, b = norm(a), norm(b)
    if len(a) < 3 or len(b) < 3:
        return None                      # 太短（「…………」之类）不判
    if a in b or b in a:
        return 0.95
    r = difflib.SequenceMatcher(None, a, b).ratio()
    ba, bb = bigrams(a), bigrams(b)
    j = len(ba & bb) / max(1, len(ba | bb))
    return min(r, j * 1.15)


def load_quiz(ch):
    p = None
    for sub in ("quiz3", "quiz4"):
        cand = os.path.join(A, sub, "%s.html" % ch)
        if os.path.exists(cand):
            p = cand
            break
    h = open(p, encoding="utf-8").read()
    d = json.loads(re.search(r"const DATA = (\{.*?\});", h, re.S).group(1))
    by_num = {str(r["n"]): r for r in d["ps"] if r.get("n")}
    scene_of = {}
    for i, sc in enumerate(d["scenes"]):
        for k in range(sc["pc_at"], sc["pc_end"]):
            scene_of[d["pc"][k]["no"]] = sc
    return d, by_num, scene_of


def main():
    ch = sys.argv[1] if len(sys.argv) > 1 else "0103"
    th = float(sys.argv[2]) if len(sys.argv) > 2 else 0.55
    d, by_num, scene_of = load_quiz(ch)
    ans = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "_answer", "scene_%s.tsv" % ch)
    raw = open(ans, encoding="utf-8").read().split("\n")
    recs, cur = [], None
    for line in raw:
        if re.match(r"^\d{4}\t", line):
            if cur is not None:
                recs.append(cur)
            cur = line
        elif cur is not None:
            cur += "\n" + line          # 台词里有换行，导出的行被拆开了
    if cur is not None:
        recs.append(cur)
    rows = []
    for line in recs:
        p = line.split("\t")
        if len(p) < 6 or p[0] == "chapter":
            continue
        rows.append({"scene": p[1], "pair": p[2], "no": int(p[3]), "text": p[4],
                     "num": p[5].strip().upper(), "rec": p[6] if len(p) > 6 else ""})
    used = collections.defaultdict(list)
    bad, missing, dup = [], [], []
    for r in rows:
        if not r["num"]:
            continue
        used[r["num"]].append(r["no"])
        ps = by_num.get(r["num"])
        if not ps:
            missing.append(r)
            continue
        s = sim(r["text"], ps["text"])
        if s is not None and s < th:
            bad.append((s, r, ps))
    print("填了的行 %d，其中编号在问卷里找不到的 %d" % (sum(1 for r in rows if r["num"]), len(missing)))
    for r in missing[:10]:
        print("   找不到 %-6s  PC%d  %s" % (r["num"], r["no"], r["text"][:30]))
    print("\n相似度 < %.2f 的 %d 行（按相似度升序）：" % (th, len(bad)))
    for s, r, ps in sorted(bad, key=lambda x: x[0])[:40]:
        print("  %.2f  %-14s PC%-5d %-34s ← %-4s %s" % (
            s, r["scene"], r["no"], r["text"][:32].replace("\n", "/"),
            r["num"], ps["text"][:32].replace("\n", "/")))
    dups = {k: v for k, v in used.items() if len(v) > 1}
    print("\n同一个编号被多行引用：%d 个（可能是有意的重复句）" % len(dups))
    for k, v in list(dups.items())[:12]:
        ps = by_num.get(k)
        print("  %-5s ×%d  PC%s  %s" % (k, len(v), ",".join(str(x) for x in v),
                                        (ps["text"][:30] if ps else "?")))
    return 0


if __name__ == "__main__":
    sys.exit(main())





