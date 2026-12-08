"""apply_review.py — 把 offiline_review.tsv 里高置信度的条目写进 JPVoice.map。

用法: apply_review.py [阈值]        默认 0.90
新条目追加到 JPVoice.map，格式 key<TAB>id<TAB>play<TAB>chapter<TAB>rec
（play 由 voiceflag.tbl 决定：PC 本来就配音的标 0，只推进游标）
"""
import sys, os, re

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")
MAP = os.path.join(GAME, "JPVoice.map")

th = float(sys.argv[1]) if len(sys.argv) > 1 else 0.90

# voiceflag
vf = set()
B = open(os.path.join(GAME, "spt", "voiceflag.tbl"), "rb").read()
m = re.search(rb"VOICEFLAGANDNAME", B)
off = m.end() if m else 0
for i in range((len(B) - off) // 16):
    s = B[off + i * 16: off + (i + 1) * 16]
    nm = s[0:8].rstrip(b"\x00").decode("cp932", "replace")
    if nm and re.fullmatch(r"[a-z0-9]{8}", nm):
        vf.add(nm)

# 已有键
have = set()
for line in open(MAP, encoding="utf-8"):
    p = line.split("\t")
    if p and p[0]:
        have.add((p[0], p[1]))

rows = []
for line in open(os.path.join(A, "offline_review.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 5 or p[0] == "chapter":
        continue
    ch, sim, pc, cid, ctext = p[0], float(p[1]), p[2], p[3], p[4]
    if sim < th or not cid:
        continue
    rows.append((ch, pc, cid))

# 记录号：从 vmc_pairs_all 里找回
rec_of = {}
for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 7 and p[4] and p[0] != "file" and p[1].isdigit():
        rec_of[(p[4], p[0])] = int(p[1])

added = 0
with open(MAP, "a", encoding="utf-8", newline="\n") as fo:
    for ch, pc, cid in rows:
        key = pc
        if (key, cid) in have:
            continue
        rec = rec_of.get((cid, ch), 0)
        play = 0 if cid in vf else 1
        fo.write("%s\t%s\t%d\t%s\t%d\n" % (key, cid, play, ch, rec))
        have.add((key, cid))
        added += 1

print("阈值 %.2f：追加 %d 条（原有 %d 条键-语音对）" % (th, added, len(have) - added))
