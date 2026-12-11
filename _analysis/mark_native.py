"""mark_native.py — 把"PC 本来就带语音"的台词在 JPVoice.map 里标成 play=0。

为什么要这一步：问卷里可能漏标了部分原生语音，实装时如果不处理，脚本自己播一遍、
补丁又播一遍 → 双声。这里用"宽松判定"（宁可多判）把它们的 play 全部置 0，
DLL 看到 play=0 就不会播补丁的语音。

用法: python _analysis/mark_native.py 0102 0103 ...        # 只报告
      python _analysis/mark_native.py 0102 ... --write      # 写回（自动备份）
"""
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
MAP = os.path.join(qb.ROOT, "JPVoice.map")


def main():
    chs = [a for a in sys.argv[1:] if a.isdigit()]
    write = "--write" in sys.argv
    loose = "--loose" in sys.argv
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    keys = {}
    for ch in chs:
        units = qb.pc_units(ch, names)
        nat = qb.native_map(ch, units, tab, loose=loose)
        ks = set()
        for u in units:
            if u["no"] in nat and u["key"]:
                ks.add(u["key"])
                if u["speaker"]:
                    ks.add(qb.norm(u["speaker"] + u["body"]))
        keys[ch] = ks
        print("%s 原生(宽松) %d 行 → %d 个 key" % (ch, len(nat), len(ks)))

    lines = open(MAP, encoding="utf-8").read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    hit = 0
    per = {}
    for i, line in enumerate(lines):
        p = line.split("\t")
        if len(p) < 5:
            continue
        ch = "0" + p[3] if len(p[3]) == 3 else p[3]
        if ch not in keys:
            continue
        if p[0] in keys[ch] and p[2] != "0":
            p[2] = "0"
            lines[i] = "\t".join(p)
            hit += 1
            per[ch] = per.get(ch, 0) + 1
    print("需要标成 play=0 的条目 %d：%s" % (hit, per))
    if not write or not hit:
        print("[dry] 未写入" if not write else "[nothing to write]")
        return 0
    bak = MAP + ".bak-native-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(MAP, bak)
    open(MAP, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("已备份 %s，写回（%d 行）" % (os.path.basename(bak), len(lines)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

