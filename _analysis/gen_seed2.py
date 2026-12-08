"""gen_seed2.py — 用 PC 自己的 `spt\\voiceflag.tbl` 挑每个角色的"预热"语音 ID。

之前的种子来自 map（PS2 侧推导），引擎不一定认识；voiceflag.tbl 才是 PC 版
真正登记过的 7,250 条语音，用它当种子最稳。
"""
import os
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
TBL = os.path.join(ROOT, "spt", "voiceflag.tbl")

d = open(TBL, "rb").read()
assert d[:16] == b"VOICEFLAGANDNAME", d[:16]
count = struct.unpack_from("<I", d, 16)[0]
print("voiceflag.tbl: %d 条" % count)

ids = []
off = 32
for i in range(count):
    rec = d[off + i * 16: off + (i + 1) * 16]
    if len(rec) < 16:
        break
    vid = rec[:8].split(b"\0")[0].decode("ascii", "replace")
    if vid:
        ids.append(vid)
print("有效 ID: %d, 例: %s" % (len(ids), ids[:5]))

# 角色分组：优先 JPVoice.chara，退回前缀表
grp = {}
chara = os.path.join(ROOT, "JPVoice.chara")
if os.path.exists(chara):
    for line in open(chara, encoding="utf-8"):
        if line.startswith("#"):
            continue
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2:
            grp[p[0]] = int(p[1])

PREF = {"ka": 0, "kn": 0, "m1": 1, "mi": 1, "az": 2, "a1": 2, "ho": 3, "h1": 3, "h5": 3,
        "sh": 4, "h2": 4, "ma": 5, "my": 5, "mt": 6, "mn": 6, "nr": 7, "nz": 7}


def group_of(vid):
    if vid in grp:
        return grp[vid]
    return PREF.get(vid[:2], -1)


best = {}
for vid in ids:
    g = group_of(vid)
    if g >= 0:
        best.setdefault(g, vid)

out = os.path.join(ROOT, "JPVoice.seed")
with open(out, "w", encoding="utf-8", newline="\n") as f:
    f.write("# JPVoice.seed - 角色分组\t预热用的 PC 原版语音 ID（来源 spt\\voiceflag.tbl）\n")
    for g in sorted(best):
        f.write("%d\t%s\n" % (g, best[g]))
        print("grp %d -> %s" % (g, best[g]))
missing = [g for g in range(8) if g not in best]
if missing:
    print("缺分组:", missing)
print("wrote", out)
