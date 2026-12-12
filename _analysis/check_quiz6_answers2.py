# -*- coding: utf-8 -*-
"""check_quiz6_answers2.py — 对 _answer\\quiz6 的答案做"内容级"体检。

第一层（check_quiz6_answers.py）已经确认：行数、行号、正文全部对得上当前页面，
没有空号、没有不存在的编号。

这一层看"填的值对不对"：
  A. 同一个编号被多行用 → 分开统计"同文孪生"（合法）和"不同文却同号"（可疑）；
  B. 同一场景内编号倒退（正常应该递增）→ 可疑；
  C. 编号的 PS 正文与该行正文相似度 <0.5 → 可疑（可能错位一行）；
  D. 答案落在"原生语音行"上（会被合成时丢掉）；
  E. 空着的行里，是否存在"唯一且高度相似"的未用编号（= 还能自动补上的机会）。

用法：
    py _analysis\\check_quiz6_answers2.py [章]
输出明细写到 _analysis\\re\\_answers_report.txt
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
REPORT = os.path.join(HERE, "re", "_answers_report.txt")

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
    only = sys.argv[1] if len(sys.argv) > 1 else None
    lines = []
    tot = collections.Counter()
    print("%-5s %6s %6s %6s %6s %6s %6s" %
          ("章", "已填", "同文同号", "异文同号", "场景内倒退", "低相似", "原生行有答案"))
    for ch in CHS:
        if only and ch != only:
            continue
        d = load_page(ch)
        pc, ps = d["pc"], d["ps"]
        psmap = {str(r["n"]): r for r in ps if r.get("n")}
        rows = {}
        for line in io.open(os.path.join(ANS, "scene6_%s.tsv" % ch), encoding="utf-8", errors="replace"):
            c = line.rstrip("\n").split("\t")
            if len(c) < 11 or c[0] == "chapter" or not c[3].isdigit():
                continue
            if c[5].strip().isdigit():
                rows[int(c[3])] = int(c[5])
        # 场景分组
        scenes = []
        for s in d["scenes"]:
            scenes.append((s.get("pc_at", 0), s.get("pc_end", len(pc))))

        def scene_of(no):          # no 是 1-based
            for k, (a, b) in enumerate(scenes):
                if a <= no - 1 < b:
                    return k
            return -1

        # A. 同号多行
        bynum = collections.defaultdict(list)
        for no, n in rows.items():
            bynum[n].append(no)
        same_txt = diff_txt = 0
        for n, nos in bynum.items():
            if len(nos) < 2:
                continue
            texts = {pc[no - 1]["text"] for no in nos}
            if len(texts) == 1:
                same_txt += len(nos) - 1
            else:
                diff_txt += 1
                lines.append("%s 编号 %d 被 %d 行共用，且正文不同：%s"
                             % (ch, n, len(nos),
                                " ｜ ".join("行%d %s" % (no, pc[no - 1]["text"][:24]) for no in nos[:4])))
        # B. 场景内倒退
        back = 0
        seq = sorted(rows.items())
        for (a, na), (b, nb) in zip(seq, seq[1:]):
            if scene_of(a) == scene_of(b) and nb <= na:
                back += 1
                if back <= 6:
                    lines.append("%s 场景内倒退：行%d(%d) → 行%d(%d)" % (ch, a, na, b, nb))
        # C. 低相似
        low = 0
        for no, n in sorted(rows.items()):
            q = psmap.get(str(n))
            if not q:
                continue
            s = sim(pc[no - 1]["text"], q["text"])
            if s < 0.5:
                low += 1
                if low <= 12:
                    lines.append("%s 行%d → %d  相似度 %.2f\n     PC %s\n     PS %s"
                                 % (ch, no, n, s, pc[no - 1]["text"][:56], q["text"][:56]))
        # D. 原生行有答案
        nat = sum(1 for no in rows if pc[no - 1]["state"] == "native")
        for no in rows:
            if pc[no - 1]["state"] == "native" and nat <= 6:
                lines.append("%s 行%d 是原生语音行，却填了 %d" % (ch, no, rows[no]))
        # E. 可自动补的空行
        used = set(rows.values())
        cand = 0
        for i, r in enumerate(pc):
            no = i + 1
            if no in rows or not r["mapped"] or r["state"] == "native":
                continue
            cands = [n for n in psmap
                     if int(n) not in used and sim(r["text"], psmap[n]["text"]) >= 0.9]
            if len(cands) == 1:
                cand += 1
                if cand <= 6:
                    lines.append("%s 行%d 空着，但 %s 几乎一致：%s ≈ %s"
                                 % (ch, no, cands[0], r["text"][:40], psmap[cands[0]]["text"][:40]))
        print("%-5s %6d %7d %8d %9d %7d %8d" % (ch, len(rows), same_txt, diff_txt, back, low, nat))
        tot["filled"] += len(rows); tot["same"] += same_txt; tot["diff"] += diff_txt
        tot["back"] += back; tot["low"] += low; tot["nat"] += nat; tot["cand"] += cand
    print("-" * 74)
    print("合计：已填 %d；同文同号（学生孪生，正常）%d；异文同号 %d；场景内倒退 %d；低相似 %d；原生行有答案 %d；"
          "空行里可高置信补上的 %d" %
          (tot["filled"], tot["same"], tot["diff"], tot["back"], tot["low"], tot["nat"], tot["cand"]))
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("明细写到 %s（%d 条）" % (REPORT, len(lines)))


main()
