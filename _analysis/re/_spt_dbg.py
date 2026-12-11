# -*- coding: utf-8 -*-
"""调试：补回来的行前后那句在 spt 记录里到底长什么样。"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
SPT = os.path.join(os.path.dirname(AN), "spt")
OUT = os.path.join(AN, "quiz6")
BAN = "「」『』（）()\u3000 \r\n\t…―—－-〜~!！?？、。,.・:："


def norm(s):
    return "".join(ch for ch in s if ch not in BAN)


def records(ch):
    b = bytes(v ^ 0xFF for v in open(os.path.join(SPT, ch + ".spt"), "rb").read())
    out, i = [], 0
    while i < len(b):
        j = b.find(b"\x00", i)
        if j < 0:
            j = len(b)
        out.append(b[i:j].decode("cp932", "replace"))
        i = j + 1
    return out


def load(ch):
    html = open(os.path.join(OUT, ch + ".html"), encoding="utf-8").read()
    return json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))


for ch, m in (sys.argv[1:] and [(sys.argv[1], int(sys.argv[2]))] or [("0103", 111), ("0304", 45)]):
    data = load(ch)
    pc = data["pc"]
    idx = next(i for i, r in enumerate(pc)
               if str((data["pre"].get(str(i)) or [None])[0]) == str(m))
    print("\n===== %s PS%s @下标 %d =====" % (ch, m, idx))
    for j in range(max(0, idx - 3), min(len(pc), idx + 4)):
        r = pc[j]
        print("  %5d pre=%-12s %-5s | %s"
              % (j, data["pre"].get(str(j)), r["kind"], r["text"].replace("\n", "⏎")[:60]))
    recs = records(ch)
    for j in (idx - 1, idx + 1):
        t = norm(pc[j]["text"])[:10]
        hits = [i for i, r in enumerate(recs) if t in norm(r)]
        print("  相邻句 %s 前缀「%s」在记录里命中 %d 处: %s" % ("前" if j < idx else "后", t, len(hits), hits[:5]))
        for i in hits[:2]:
            print("     记录 %d : %r" % (i, recs[i][:90]))
            for k in range(i + 1, min(i + 5, len(recs))):
                print("       +%d %r" % (k - i, recs[k][:90]))
