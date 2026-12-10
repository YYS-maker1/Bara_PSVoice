# -*- coding: utf-8 -*-
"""apply_quiz5_cleanup.py —— 把"用户明确改掉的那几行"从 JPVoice.map 里撤掉。

quiz5 的落地是"只加不改"（apply_scene_map.py），所以：
  · 把编号改成别的 → 会自动新增/更新；
  · 把编号**清空**（这行不该配音）→ 旧条目还在，得单独删。

这个脚本只处理一个小名单（用户复核时明确清空的行），按 (key, 章, rec) 精确删，
不动同 key 的其它位置。

用法：python _analysis/apply_quiz5_cleanup.py [--dry]
"""
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = qb.ROOT
MAP = os.path.join(ROOT, "JPVoice.map")
QI = os.path.join(qb.A, "quiz5")
PUNCT = set("‐—―－")

# (章, 页面行号 1 起) —— 用户复核时把这几行的编号清空了
CLEARED = [("0102", 411), ("0105", 1738), ("0105", 1801), ("0405", 573)]


def norm(s):
    s = (s or "").replace("\r", "").replace("\n", "").replace("\u23ce", "")
    s = s.replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def main():
    dry = "--dry" in sys.argv
    lines = open(MAP, encoding="utf-8").read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    todo = []
    for ch, row in CLEARED:
        p = os.path.join(QI, "%s.html" % ch)
        d = json.loads(re.search(r"const DATA = (\{.*?\});", open(p, encoding="utf-8").read(), re.S).group(1))
        e = d["pc"][row - 1]
        v = (d["pre"] or {}).get(str(e["no"]))
        if not v:
            print("!! %s 行 %d 在页面里没有预填，跳过" % (ch, row))
            continue
        r = next((x for x in d["ps"] if x["n"] == v[0]), None)
        if not r:
            continue
        keys = {norm(e["text"])}
        if e["spk"]:
            keys.add(norm(e["spk"] + e["text"]))
        todo.append((ch, row, keys, str(int(ch)), str(r["rec"]), r["vid"], e["text"][:30]))
    kill = set()
    for ch, row, keys, chcol, rec, vid, txt in todo:
        n = 0
        for i, line in enumerate(lines):
            if i in kill:
                continue
            f = line.split("\t")
            if len(f) < 5:
                continue
            if f[0] in keys and f[3] == chcol and f[4] == rec:
                kill.add(i)
                n += 1
        print("%s 行%-5d %-32s → 删 %d 条 (rec %s / %s)" % (ch, row, txt, n, rec, vid))
    if not kill:
        print("没有要删的")
        return 0
    if dry:
        print("[dry] 未写入")
        return 0
    bak = MAP + ".bak-quiz5clean-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(MAP, bak)
    out = [l for i, l in enumerate(lines) if i not in kill]
    open(MAP, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    print("已备份 %s\n删掉 %d 行，map 现在 %d 行" % (os.path.basename(bak), len(kill), len(out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
