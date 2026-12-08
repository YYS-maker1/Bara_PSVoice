"""gen_seed.py — 为每个角色挑一条"PC 本来就有配音"的语音 ID，用来预热角色音量。

输出 JPVoice.seed：`角色分组<TAB>语音ID`。DLL 启动后会静默播一遍这些 ID，
从引擎那里读回它给该角色算的音量，从而不依赖"玩家先去别处听过"。
"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"

grp = {}
for line in open(ROOT + r"\JPVoice.chara", encoding="utf-8"):
    if line.startswith("#"):
        continue
    p = line.rstrip("\n").split("\t")
    if len(p) >= 2:
        grp[p[0]] = int(p[1])

best = {}
for line in open(ROOT + r"\JPVoice.map", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 3 or not p[1]:
        continue
    vid = p[1]
    g = grp.get(vid, -1)
    if g < 0:
        continue
    if p[2] == "1":          # 1 = 需要补语音，不是 PC 自带
        continue
    best.setdefault(g, vid)

path = ROOT + r"\JPVoice.seed"
with open(path, "w", encoding="utf-8", newline="\n") as f:
    f.write("# JPVoice.seed - 角色分组\t用于预热角色音量的原版语音 ID\n")
    for g in sorted(best):
        f.write("%d\t%s\n" % (g, best[g]))
        print("grp %d -> %s" % (g, best[g]))
print("wrote", path)
