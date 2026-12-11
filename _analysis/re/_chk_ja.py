# -*- coding: utf-8 -*-
"""为什么 0102 下标 2681「Ｊ，Ａ……」没被填：直接复算那一处的 bucket / 候选。"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, AN)
import quiz_build as qb
import quiz6_build as q6

tab = qb.ps_records()
data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", open(
    os.path.join(AN, "quiz6", "0102.html"), encoding="utf-8").read(), re.S).group(1))
pc, pre = data["pc"], data["pre"]
prv, nxt = q6._anchors(pc, pre)
for i in (2676, 2681, 2710):
    r = pc[i]
    print("下标 %d  显示 %d  pre=%s  mapped=%s state=%s prv=%s nxt=%s\n    正文 %r"
          % (i, i + 1, pre.get(str(i)), r["mapped"], r["state"], prv[i], nxt[i], r["text"]))
    num = q6.ps_numbering("0102", tab)
    for n in range((prv[i] or 0) + 1, (nxt[i] or 0)):
        body = num.get(n, ("", "", ""))[2]
        print("       候选 %d  match=%s  sim=%.2f  PS %r"
              % (n, (qb.norm(qb.body_of(r["text"])) == num.get(n, ("", "", ""))[0] and bool(num.get(n, ("", "", ""))[0]))
                 or q6._qkey(r["text"]) == q6._qkey(body), q6._sim(r["text"], body), body[:40]))
