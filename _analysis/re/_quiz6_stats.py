"""_quiz6_stats.py — quiz6 的总体统计（给用户看：新增多少行、需要填多少）。

用法：
    py _analysis\\re\\_quiz6_stats.py
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
Q5 = os.path.join(ROOT, "_analysis", "quiz5")
Q6 = os.path.join(ROOT, "_analysis", "quiz6")


def load(path):
    h = io.open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S)
    return json.loads(m.group(1)) if m else None


def main():
    tot5 = tot6 = dial = new_rows = 0
    new_dial = new_pre = new_todo = 0
    rows = []
    for f in sorted(os.listdir(Q6)):
        if not f.endswith(".html") or f == "index.html":
            continue
        ch = f[:-5]
        d6 = load(os.path.join(Q6, f))
        d5 = load(os.path.join(Q5, f)) if os.path.exists(os.path.join(Q5, f)) else None
        n5 = len(d5["pc"]) if d5 else 0
        n6 = len(d6["pc"])
        tot5 += n5
        tot6 += n6
        pre = d6["pre"]
        nd = sum(1 for p in d6["pc"] if p["kind"] in ("line", "psych"))
        dial += nd
        # 新增行 = quiz6 里、quiz5 没有的行号位置（按行号 > quiz5 行数粗略界不了，这里按正文集合算）
        k5 = set()
        if d5:
            for p in d5["pc"]:
                k5.add(p["text"].replace("\n", ""))
        add = 0
        for p in d6["pc"]:
            if p["text"].replace("\n", "") in k5:
                continue
            add += 1
            if p["kind"] in ("line", "psych"):
                new_dial += 1
                if str(p["no"]) in pre:
                    new_pre += 1
                else:
                    new_todo += 1
        new_rows += add
        rows.append((ch, n5, n6, add, nd, len(pre)))
    for ch, n5, n6, add, nd, npre in rows:
        print("%s  行 %4d → %4d（+%d）  台词行 %4d  预填 %4d" % (ch, n5, n6, add, nd, npre))
    print("-" * 70)
    print("PC 行合计：%d → %d（+%d，+%.1f%%）" % (tot5, tot6, tot6 - tot5, 100.0 * (tot6 - tot5) / max(1, tot5)))
    print("台词行合计：%d" % dial)
    print("新增行里：台词 %d 条，其中已预填 %d、需要你填 %d" % (new_dial, new_pre, new_todo))


main()
