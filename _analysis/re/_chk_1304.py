# -*- coding: utf-8 -*-
"""定位截图那一段：PS 编号 1304~1308 是哪个章、正文各是什么、问卷里对应行现在什么状态。"""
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
    t = num.get(1307, ("", "", ""))[2]
    if "あのう" in t:
        print("章 %s：PS 1304~1308" % ch)
        for n in range(1302, 1310):
            k, sp, body = num.get(n, ("", "", ""))
            print("   %d  %-6s normkey=%r  正文 %s" % (n, sp, k, body.replace("\n", "⏎")))
        html = open(os.path.join(AN, "quiz6", ch + ".html"), encoding="utf-8").read()
        data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))
        pc, pre = data["pc"], data["pre"]
        for i, r in enumerate(pc):
            if "納得" in r["text"] and "無袖" in r["text"]:
                print("   问卷下标 %d 附近：" % i)
                for j in range(i - 1, i + 6):
                    rr = pc[j]
                    print("      显示%4d pre=%-12s %-5s mapped=%-5s %-6s | %s"
                          % (j + 1, pre.get(str(j)), rr["kind"], rr["mapped"],
                             rr.get("speaker") or "-", rr["text"].replace("\n", "⏎")[:46]))
                break
        break
