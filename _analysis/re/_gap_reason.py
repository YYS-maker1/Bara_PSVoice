# -*- coding: utf-8 -*-
"""剩下的"差2缺口"为什么没填：按原因分类（正文不一致到什么程度），给下一步做依据。"""
import collections, difflib, io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, AN)
import quiz_build as qb
import quiz6_build as q6

tab = qb.ps_records()
CHS = ["0102", "0103", "0104", "0105", "0106", "0107", "0304", "0305", "0306",
       "0307", "0405", "0406", "0407", "0506", "0507", "0607"]
cnt = collections.Counter()
samples = collections.defaultdict(list)
for ch in CHS:
    num = q6.ps_numbering(ch, tab)
    data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", open(
        os.path.join(AN, "quiz6", ch + ".html"), encoding="utf-8").read(), re.S).group(1))
    pc, pre = data["pc"], data["pre"]
    n = len(pc)
    prv = [None] * n
    cur = None
    for i in range(n):
        if str(i) in pre:
            cur = pre[str(i)][0]
        prv[i] = cur
    nxt = [None] * n
    cur = None
    for i in range(n - 1, -1, -1):
        if str(i) in pre:
            cur = pre[str(i)][0]
        nxt[i] = cur
    for i, r in enumerate(pc):
        if str(i) in pre or not r.get("mapped") or r.get("state") == "native":
            continue
        lo, hi = prv[i], nxt[i]
        if lo is None or hi is None or hi - lo != 2:
            continue
        m = lo + 1
        t = num.get(m, ("", "", ""))[2]
        if not t:
            cnt["PS 该号没有正文"] += 1
            continue
        a, b = q6._qkey(r["text"]), q6._qkey(t)
        ra = re.sub(r"[…‥.]+", "…", a)
        rb = re.sub(r"[…‥.]+", "…", b)
        if ra == rb:
            cnt["只差点数不同"] += 1
            samples["只差点数不同"].append((ch, i + 1, m, r["text"], t))
        else:
            ratio = difflib.SequenceMatcher(None, ra, rb).ratio()
            if ratio >= 0.85:
                cnt["≥0.85 相似"] += 1
                samples["≥0.85 相似"].append((ch, i + 1, m, r["text"], t))
            else:
                cnt["差得多"] += 1
                samples["差得多"].append((ch, i + 1, m, r["text"], t))

print("剩下未填的差2缺口分类：")
for k, v in cnt.most_common():
    print("  %-16s %d" % (k, v))
for k in ("只差点数不同", "≥0.85 相似"):
    print("\n--- %s 前 12 例 ---" % k)
    for ch, no, m, a, b in samples[k][:12]:
        print("  %s 行%-5d → %-6d\n     问卷 %s\n     PS   %s"
              % (ch, no, m, a.replace("\n", "⏎")[:56], b.replace("\n", "⏎")[:56]))
