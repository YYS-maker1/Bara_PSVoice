# -*- coding: utf-8 -*-
"""语音 id 在 spt 里的位置分布：是和文本记录交错，还是单独一张表？"""
import io, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
SPT = os.path.join(HERE, "..", "..", "spt", "0102.spt")
buf = bytes(b ^ 0xFF for b in open(SPT, "rb").read())
print("大小", len(buf))

# 1) 所有 id 的位置
ids = [(m.start(), m.group().decode()) for m in re.finditer(rb"[a-z]{2}[0-9]{6}", buf)]
print("id 数", len(ids), "首个", ids[:3], "末个", ids[-3:])

# 2) 记录切分，统计空记录 / 文本记录 / id 记录
recs = []
i = 0
while i < len(buf):
    j = buf.find(b"\x00", i)
    if j < 0:
        j = len(buf)
    recs.append((i, buf[i:j]))
    i = j + 1
print("记录总数", len(recs))

empty = [o for o, r in recs if not r.strip()]
hasid = [(o, r) for o, r in recs if re.fullmatch(rb"[a-z]{2}[0-9]{6}", r.strip())]
kana = re.compile("[\u3041-\u309f\u30a0-\u30ff]")
text = [(o, r) for o, r in recs if kana.search(r.decode("cp932", "replace"))]
print("空记录", len(empty), "纯 id 记录", len(hasid), "含假名记录", len(text))

# 3) 位置分布：把文件每 10% 一段，看 id 落在哪
print("\n=== id 位置分布（每 5% 段）===")
seg = len(buf) // 20
cnt = [0] * 20
for o, _ in ids:
    cnt[min(19, o // seg)] += 1
for k, c in enumerate(cnt):
    print("  %2d%%-%2d%%  %4d" % (k * 5, k * 5 + 5, c))

# 4) id 和相邻记录的关系
print("\n=== 前 6 个 id 的上下文记录 ===")
for o, name in ids[:6]:
    print("\n  id %s @%d" % (name, o))
    for oo, rr in recs:
        if abs(oo - o) <= 90:
            print("     %7d %-30s | %s" % (oo, " ".join("%02X" % c for c in rr[:4]),
                                           rr.decode("cp932", "replace").replace("\r\n", "⏎")[:60]))

# 5) 空记录都长什么样 / 分布
print("\n=== 空记录（去重计数）===")
print("  连续空记录长度分布：")
run = 1
runs = []
for k in range(1, len(recs)):
    if not recs[k][1].strip() and not recs[k - 1][1].strip():
        run += 1
    else:
        if run > 1:
            runs.append(run)
        run = 1
print("   ", sorted(set(runs))[:20], "共", len(runs), "段")
