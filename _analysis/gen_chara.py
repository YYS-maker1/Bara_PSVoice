"""gen_chara.py — 离线把"每条语音 ID 属于哪个角色"确定下来（不靠前缀猜）。

数据源：`_analysis/vmc_pairs.tsv`（每条记录带说话人名 + 语音 ID，28k+ 行）。
输出：`JPVoice.chara`（制表符两列：语音ID / 角色分组号），随 map/idx 一起发布。

分组号与引擎「登場人物別音声」的 8 个主角对应（顺序同 spt\\charaname.xtx 去掉 no）：
    0 要  1 幹彦  2 あずさ  3 抱月  4 繁  5 真弓  6 光伸  7 憲実    -1 其他（学生/路人等）
"""
import collections
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PAIRS = os.path.join(ROOT, "_analysis", "vmc_pairs.tsv")
OUT = os.path.join(ROOT, "JPVoice.chara")

GROUPS = {"要": 0, "幹彦": 1, "あずさ": 2, "抱月": 3, "繁": 4, "真弓": 5, "光伸": 6, "憲実": 7}


def main():
    votes = collections.defaultdict(collections.Counter)
    n = 0
    with open(PAIRS, encoding="utf-8", errors="replace") as f:
        header = f.readline().rstrip("\n").split("\t")
        try:
            iv = header.index("voice_id")
            it = header.index("text")
        except ValueError:
            print("unexpected header:", header)
            return
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) <= max(iv, it):
                continue
            vid = p[iv].strip()
            txt = p[it]
            if not vid or not txt:
                continue
            speaker = ""
            for line0 in txt.replace("\r", "\n").split("\n"):
                line0 = line0.strip()
                if not line0:
                    continue
                for name in GROUPS:
                    if line0.startswith(name):
                        speaker = name
                        break
                break
            if speaker:
                votes[vid][speaker] += 1
                n += 1

    lines, stat = [], collections.Counter()
    for vid, c in votes.items():
        name, _ = c.most_common(1)[0]
        grp = GROUPS[name]
        lines.append("%s\t%d\t%s" % (vid, grp, name))
        stat[name] += 1
    lines.sort()
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("# JPVoice.chara - 语音ID\t角色分组\t角色名  (生成：_analysis/gen_chara.py)\n")
        f.write("# 分组: 0要 1幹彦 2あずさ 3抱月 4繁 5真弓 6光伸 7憲実\n")
        f.write("\n".join(lines) + "\n")
    print("rows with speaker: %d, ids: %d -> %s" % (n, len(lines), OUT))
    for name, cnt in stat.most_common():
        print("   %-6s %5d" % (name, cnt))


main()
