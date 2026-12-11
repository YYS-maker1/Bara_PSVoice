# -*- coding: utf-8 -*-
"""0102 的 PS 870~878 正文 + 问卷里这些号现在挂在哪些行上。"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, AN)
import quiz_build as qb
import quiz6_build as q6

tab = qb.ps_records()
num = q6.ps_numbering("0102", tab)
print("== PS 868~880 ==")
for n in range(868, 881):
    k, sp, body = num.get(n, ("", "", ""))
    print("   %d  %-6s %s" % (n, sp, body.replace("\n", "⏎")))

data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", open(
    os.path.join(AN, "quiz6", "0102.html"), encoding="utf-8").read(), re.S).group(1))
pc, pre = data["pc"], data["pre"]
print("\n== 问卷里挂着 868~880 的行 ==")
for i, r in enumerate(pc):
    v = pre.get(str(i))
    if v and 868 <= v[0] <= 880:
        print("   显示%5d pre=%-12s %-5s | %s" % (i + 1, v, r["kind"], r["text"].replace("\n", "⏎")[:48]))
print("\n== 2670~2690 的 prv/nxt ==")
prv, nxt = q6._anchors(pc, pre)
for i in range(2669, 2690):
    print("   显示%5d pre=%-10s prv=%-6s nxt=%-6s | %s"
          % (i + 1, pre.get(str(i)), prv[i], nxt[i], pc[i]["text"].replace("\n", "⏎")[:40]))
