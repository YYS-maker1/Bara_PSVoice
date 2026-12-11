r"""apply_choices.py — 读问卷导出的 choices.tsv，把选择的候选写进 JPVoice.map。

用法: apply_choices.py <choices.tsv>
格式: chapter <TAB> pc_text <TAB> pick      (pick 是语音 ID，或 "-" 表示跳过)
"""
import sys, os, re

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
GAME = r"D:\Cyc Rose\Bara_re"
A = os.path.join(GAME, "_analysis")
MAP = os.path.join(GAME, "JPVoice.map")

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.expanduser("~"), "Downloads", "choices.tsv")
if not os.path.exists(src):
    raise SystemExit("找不到 %s" % src)

# PC 已配音 ID
vf = set()
B = open(os.path.join(GAME, "spt", "voiceflag.tbl"), "rb").read()
m = re.search(rb"VOICEFLAGANDNAME", B)
off = m.end() if m else 0
for i in range((len(B) - off) // 16):
    s = B[off + i * 16: off + (i + 1) * 16]
    nm = s[0:8].rstrip(b"\x00").decode("cp932", "replace")
    if nm and re.fullmatch(r"[a-z0-9]{8}", nm):
        vf.add(nm)

rec_of = {}
for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 7 and p[4] and p[0] != "file" and p[1].isdigit():
        rec_of[(p[4], p[0])] = int(p[1])

have = set()
for line in open(MAP, encoding="utf-8"):
    p = line.split("\t")
    if len(p) >= 2:
        have.add((p[0], p[1]))

added = skipped = 0
with open(MAP, "a", encoding="utf-8", newline="\n") as fo:
    for line in open(src, encoding="utf-8"):
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 3 or p[0] == "chapter":
            continue
        ch, pc, pick = p[0], p[1], p[2].strip()
        if not pick or pick == "-":
            skipped += 1
            continue
        if (pc, pick) in have:
            continue
        rec = rec_of.get((pick, ch), 0)
        play = 0 if pick in vf else 1
        fo.write("%s\t%s\t%d\t%s\t%d\n" % (pc, pick, play, ch, rec))
        have.add((pc, pick))
        added += 1

print("追加 %d 条，跳过 %d 条 -> %s" % (added, skipped, MAP))
