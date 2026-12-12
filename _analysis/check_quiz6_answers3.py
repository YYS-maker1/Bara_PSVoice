# -*- coding: utf-8 -*-
"""check_quiz6_answers3.py — 第三层体检（在 1/2 层基础上把口径做细）。

与第 2 层的区别：
  · "同号多行"用**归一化正文**判是否同一句（上一版用原始文本，折行不同就误报）；
  · 倒退拆成"相等"（同号孪生／重复句，正常）和"严格倒退"（可疑）；
  · 按场景统计填写率，找出"整场一句没填"的地方（判断是不是真的答完了）。

输出：屏幕一份摘要 + _analysis\\re\\_answers_detail.txt 明细。
"""
import collections
import difflib
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
ANS = os.path.join(ROOT, "_answer", "quiz6")
QUIZ = os.path.join(ROOT, "_analysis", "quiz6")
OUT = os.path.join(HERE, "re", "_answers_detail.txt")

CHS = ["0102", "0103", "0104", "0105", "0106", "0107", "0304", "0305", "0306", "0307",
       "0405", "0406", "0407", "0506", "0507", "0607"]
BAN = "「」『』（）()\u3000 \r\n\t…―—－-〜~!！?？、。,.・:："


def qk(t):
    s = (t or "").replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return s.replace("『", "「").replace("』", "」")


def sim(a, b):
    a, b = qk(a), qk(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def load_page(ch):
    h = io.open(os.path.join(QUIZ, ch + ".html"), encoding="utf-8").read()
    return json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))


def main():
    det = []
    tot = collections.Counter()
    print("%-5s %6s %6s %5s %5s %6s %6s %7s" %
          ("章", "已填", "待填", "空", "同号", "同号异文", "倒退", "冷场"))
    for ch in CHS:
        d = load_page(ch)
        pc, ps, scenes = d["pc"], d["ps"], d["scenes"]
        psmap = {str(r["n"]): r for r in ps if r.get("n")}
        rows = {}
        for line in io.open(os.path.join(ANS, "scene6_%s.tsv" % ch), encoding="utf-8", errors="replace"):
            c = line.rstrip("\n").split("\t")
            if len(c) < 11 or c[0] == "chapter" or not c[3].isdigit():
                continue
            if c[5].strip().isdigit():
                rows[int(c[3])] = int(c[5])
        want = sum(1 for r in pc if r["mapped"])

        # 同号多行：看归一化正文是否相同
        bynum = collections.defaultdict(list)
        for no, n in rows.items():
            bynum[n].append(no)
        eq = conflict = 0
        conflicts = []
        for n, nos in bynum.items():
            if len(nos) < 2:
                continue
            keys = {qk(pc[no - 1]["text"]) for no in nos}
            if len(keys) == 1:
                eq += 1
            else:
                conflict += 1
                conflicts.append((ch, n, nos))

        # 场景分组
        def scene_of(no):
            for k, s in enumerate(scenes):
                if s.get("pc_at", 0) <= no - 1 < s.get("pc_end", len(pc)):
                    return k
            return -1

        # 倒退（只看相邻两条已填）
        strict = 0
        seq = sorted(rows.items())
        for (a, na), (b, nb) in zip(seq, seq[1:]):
            if scene_of(a) != scene_of(b):
                continue
            if nb < na:
                strict += 1
                det.append("倒退 %s 行%d(%d) → 行%d(%d)\n    %s\n    %s"
                           % (ch, a, na, b, nb, pc[a - 1]["text"][:56], pc[b - 1]["text"][:56]))

        # 每场景填写率
        cold = []
        for k, s in enumerate(scenes):
            a, b = s.get("pc_at", 0), s.get("pc_end", len(pc))
            idx = [i + 1 for i in range(max(0, a), min(len(pc), b)) if pc[i]["mapped"]]
            if len(idx) < 8:
                continue
            filled = sum(1 for no in idx if no in rows)
            if filled * 10 <= len(idx):          # 填写率 ≤10%
                cold.append((s["title"], len(idx), filled))
                det.append("冷场 %s 「%s」：待填 %d 行，只填了 %d 行" % (ch, s["title"], len(idx), filled))

        for ch_, n, nos in conflicts:
            det.append("同号异文 %s 编号 %d ← %s\n    %s" % (ch_, n, nos,
                       "\n    ".join("行%d %s" % (no, pc[no - 1]["text"][:60]) for no in nos[:4])))
        print("%-5s %6d %6d %5d %5d %7d %6d %7d"
              % (ch, len(rows), want, want - len(rows), eq, conflict, strict, len(cold)))
        tot["filled"] += len(rows); tot["want"] += want; tot["eq"] += eq
        tot["conflict"] += conflict; tot["strict"] += strict; tot["cold"] += len(cold)
    print("-" * 70)
    print("合计：已填 %d / 待填 %d（空 %d）；同号同文 %d 组；同号异文 %d 组；严格倒退 %d 处；冷场场景 %d 个"
          % (tot["filled"], tot["want"], tot["want"] - tot["filled"], tot["eq"],
             tot["conflict"], tot["strict"], tot["cold"]))
    io.open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(det) + "\n")
    print("明细：%s（%d 条）" % (OUT, len(det)))


main()
