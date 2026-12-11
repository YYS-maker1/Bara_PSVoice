"""merge_pairs.py — 合并 PS2 与 PSP 的配对，产出 build_map 用的 7 列格式。

PS2: file rec pos no voice_id txtpos text
PSP: file rec no voice_id text

PSP 独有（special / syuki / op / 0102_2 等附加剧本）的条目：
  章节号能转成数字就用数字，否则写 -1（运行时的"通配章节"）。
"""
import sys, os, re

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = r"D:\Cyc Rose\Bara_re\_analysis"
OUT = os.path.join(A, "vmc_pairs_all.tsv")

rows = []
seen = set()

# PS2 优先
for line in open(os.path.join(A, "vmc_pairs.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 7 or p[0] == "file":
        continue
    key = (p[4], p[6])
    if p[4] and key in seen:
        continue
    if p[4]:
        seen.add(key)
    rows.append(p)

ps2n = len(rows)

added = 0
for line in open(os.path.join(A, "psp_pairs.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 5 or p[0] == "file":
        continue
    f, rec, no, vid, text = p[0], p[1], p[2], p[3], p[4]
    if not vid:
        continue
    key = (vid, text)
    if key in seen:
        continue
    seen.add(key)
    if f.isdigit():
        continue          # 数字章节 PS2 已经覆盖，混进来会打乱记录号窗口
    chapter = "-1"
    rows.append([chapter, rec, "0", no, vid, "0", text])
    added += 1

with open(OUT, "w", encoding="utf-8", newline="\n") as fo:
    fo.write("file\trec\tpos\tno\tvoice_id\ttxtpos\ttext\n")
    for r in rows:
        fo.write("\t".join(r) + "\n")

print("PS2 %d 条 + PSP 新增 %d 条 = %d 条 -> %s" % (ps2n, added, len(rows), OUT))
wild = sum(1 for r in rows if r[0] == "-1")
print("其中通配章节(附加剧本) %d 条" % wild)
