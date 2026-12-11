# -*- coding: utf-8 -*-
"""查截图那处：PC 行 2682 要「，　Ａ……」为什么没被自动填。"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, AN)
import quiz_build as qb
import quiz6_build as q6

tab = qb.ps_records()
CHS = ["0102", "0103", "0104", "0105", "0106", "0107", "0304", "0305", "0306",
       "0307", "0405", "0406", "0407", "0506", "0507", "0607"]
for ch in CHS:
    num = q6.ps_numbering(ch, tab)
    body = num.get(874, ("", "", ""))[2]
    if "Ａ" in body and "，" in body:
        print("章 %s：PS 874 = %r  _qkey=%r" % (ch, body, q6._qkey(body)))
        data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", open(
            os.path.join(AN, "quiz6", ch + ".html"), encoding="utf-8").read(), re.S).group(1))
        pc, pre = data["pc"], data["pre"]
        i = 2681
        for j in range(i - 3, i + 5):
            r = pc[j]
            print("   显示%5d pre=%-12s %-5s mapped=%-5s state=%-7s | %r  qkey=%r"
                  % (j + 1, pre.get(str(j)), r["kind"], r["mapped"], r["state"],
                     r["text"], q6._qkey(r["text"])))
        # 前后最近的已填编号
        used = {v[0] for v in pre.values()}
        print("   874 已被占用？", 874 in used)
        for j in range(i, -1, -1):
            if str(j) in pre:
                print("   前面最近已填：行%d → %d" % (j + 1, pre[str(j)][0]))
                break
        for j in range(i, len(pc)):
            if str(j) in pre:
                print("   后面最近已填：行%d → %d" % (j + 1, pre[str(j)][0]))
                break
        else:
            print("   后面没有已填的行 → hi=None，规则跳过")
        break
