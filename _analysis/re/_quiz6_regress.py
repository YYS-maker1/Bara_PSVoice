"""_quiz6_regress.py — 回归检查：quiz5 里有的 PC 行，quiz6 里还在不在（按归一化正文比）。

新解析器不应该让任何原来正常的行"变短/消失"。这里只比正文（去掉说话人和标点），
统计 quiz5 有、quiz6 没有的行，并把它们列出来（可能是被削、也可能是在 quiz6 里被拆/合并）。

用法：
    py _analysis\\re\\_quiz6_regress.py [章]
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
PUNCT = set("「」『』（）()…―—－-〜〜~!！?？、。,.・:：♪☆★")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def body_of(t):
    for ch in "「『（(":
        k = t.find(ch)
        if k >= 0 and k <= 12:
            return t[k:]
    return t


def load(path):
    if not os.path.exists(path):
        return None
    h = io.open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S)
    if not m:
        return None
    return json.loads(m.group(1))


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    tot5 = tot_lost = 0
    lost_all = []
    for f in sorted(os.listdir(Q5)):
        if not f.endswith(".html") or f == "index.html":
            continue
        ch = f[:-5]
        if only and ch != only:
            continue
        d5 = load(os.path.join(Q5, f))
        d6 = load(os.path.join(Q6, f))
        if not d5 or not d6:
            continue
        have6 = "\n".join(norm(body_of(p["text"])) for p in d6["pc"])
        lost = []
        for p in d5["pc"]:
            k = norm(body_of(p["text"]))
            if not k:
                continue
            tot5 += 1
            if k in have6:
                continue
            lost.append(p)
        tot_lost += len(lost)
        print("%s  quiz5 行 %d，quiz6 里找不到正文的 %d 条" % (ch, len(d5["pc"]), len(lost)))
        for p in lost[:6]:
            print("    行%-5d %-5s %s" % (p["no"] + 1, p["kind"], p["text"].replace("\n", "⏎")[:70]))
        lost_all += [(ch, p) for p in lost]
    print("总计：quiz5 %d 行里，%d 条在 quiz6 找不到（%.2f%%）"
          % (tot5, tot_lost, 100.0 * tot_lost / max(1, tot5)))


main()
