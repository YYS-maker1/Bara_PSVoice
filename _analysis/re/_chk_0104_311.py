# -*- coding: utf-8 -*-
"""查 0104「それにしても驚いたなあ。要君は心臓でも患っているのかい？」：
PS 里有没有、spt 池里有几份、问卷 311/312 附近长什么样。"""
import io, json, os, re, sys, collections

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))          # _analysis
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))  # 仓库根
sys.path.insert(0, AN)
import quiz_build as qb
import quiz6_build as q6

CH = "0104"
NEEDLE = "それにしても驚いた"
PUNCT = "「」『』（）()\u3000 \r\n\t…―—－-〜~!！?？、。,.・:："


def norm(s):
    return "".join(ch for ch in s if ch not in PUNCT)


# ---- 1) PS 侧
print("=== PS 侧（vmc_pairs.tsv）找「%s」 ===" % NEEDLE)
tab = qb.ps_records()
for rec, vid, text in tab.get(CH, []):
    if NEEDLE in text:
        print("  rec=%s vid=%s  %s" % (rec, vid, text.replace("\n", "⏎")))

num = q6.ps_numbering(CH, tab)
for n, (k, sp, body) in num.items():
    if NEEDLE in body:
        print("  → PS 编号 %d，说话人 %s，正文 %s" % (n, sp, body.replace("\n", "⏎")))

# ---- 2) spt 池里几份
b = bytes(v ^ 0xFF for v in open(os.path.join(ROOT, "spt", CH + ".spt"), "rb").read())
recs, i = [], 0
while i < len(b):
    j = b.find(b"\x00", i)
    if j < 0:
        j = len(b)
    recs.append(b[i:j].decode("cp932", "replace"))
    i = j + 1
hits = [k for k, r in enumerate(recs) if NEEDLE in r]
print("\n=== spt 池里出现 %d 次 ===" % len(hits))
for k in hits:
    print("  --- 记录 %d ---" % k)
    for j in range(max(0, k - 2), min(len(recs), k + 3)):
        mark = ">>" if j == k else "  "
        print("   %s %5d %r" % (mark, j, recs[j][:80]))

# ---- 3) 问卷 311/312 附近
html = open(os.path.join(AN, "quiz6", CH + ".html"), encoding="utf-8").read()
data = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))
pc, pre = data["pc"], data["pre"]
print("\n=== 问卷（显示号 = 下标+1）下标 300..320 ===")
for i in range(300, 322):
    r = pc[i]
    print("  显示%4d no=%4d pre=%-12s %-5s %-6s | %s"
          % (i + 1, r["no"], pre.get(str(i)), r["kind"], r.get("speaker") or "-",
             r["text"].replace("\n", "⏎")[:52]))
